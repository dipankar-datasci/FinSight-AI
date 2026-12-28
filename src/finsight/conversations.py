"""Conversational copilot adapter: bounded scope tracking and safe follow-up resolution.

Sits outside Engine/LangGraph: resolves obvious multi-turn references deterministically
into standalone Query/FilingQuery payloads, clarifies genuine ambiguity, enforces filing locks,
and retains the last valid context on unsupported or clarification turns.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .agent import TICKER_ALIASES
from .facts import ALIASES, ALL_METRICS
from .query_understanding import (
    DOC_REQUEST,
    EXPLANATION,
    NOT_INDEXED,
    OUTSIDE_NAMES,
    SUB_ANNUAL,
    SUB_UNIT,
    metric_mentions,
    fiscal_year_scope,
    unsupported_reason,
    unresolved_subrequest,
    unsupported_numeric_operation,
)

_PRONOUN_RE = re.compile(r"\b(it|its|they|them|their|that company|that firm|same company)\b", re.I)
_TOPIC_RE = re.compile(
    r"\b(risks?|risk factors?|cyber\w*|regulatory|regulation|privacy|antitrust|litigation|"
    r"supply chain|suppliers?|competition|competitive|cloud|aws|tariffs?|outlook|disclosures?)\b",
    re.I,
)
_FOLLOWUP_INTRO_RE = re.compile(r"^\s*(?:what|how)\s+about\b|^\s*and\b", re.I)

_METRIC_PHRASE = {
    "revenue": "revenue",
    "operating_income": "operating income",
    "net_income": "net income",
    "assets": "total assets",
    "current_assets": "current assets",
    "current_liabilities": "current liabilities",
    "total_liabilities": "total liabilities",
    "operating_cash_flow": "operating cash flow",
    "cash_and_equivalents": "cash and cash equivalents",
    "revenue_growth_pct": "revenue growth percentage",
    "operating_margin_pct": "operating margin",
    "net_margin_pct": "net margin",
    "current_ratio": "current ratio",
    "operating_cash_flow_margin_pct": "operating cash flow margin",
}


@dataclass
class ResolvedTurn:
    action: str  # "query" | "filing_query" | "clarify" | "unsupported"
    standalone_question: str
    tickers: list[str]
    fiscal_years: list[int]
    metrics_hint: list[str]
    topic_hint: str
    reason: str = ""
    used_context: bool = False


def extract_tickers_from_text(text: str, available_tickers: set[str]) -> tuple[list[str], list[str]]:
    """Return (known_tickers, outside_tickers_or_names) mentioned in text."""
    lower = text.lower()
    found: list[str] = []
    outside: list[str] = []

    for tok in re.findall(r"\b[A-Za-z]{2,6}\b", text):
        up = tok.upper()
        if up in available_tickers and up not in found:
            found.append(up)
        elif up in OUTSIDE_NAMES and up not in available_tickers and up not in outside:
            outside.append(up)

    for ticker, names in TICKER_ALIASES.items():
        if ticker in available_tickers:
            if any(re.search(rf"\b{re.escape(nm)}\b", lower) for nm in names) and ticker not in found:
                found.append(ticker)

    for ticker, names in OUTSIDE_NAMES.items():
        if ticker not in available_tickers:
            if any(re.search(rf"\b{re.escape(nm)}\b", lower) for nm in names) and ticker not in outside:
                outside.append(ticker)

    return found, outside


def extract_years_from_text(text: str) -> list[int]:
    return fiscal_year_scope(text)[0]


def extract_metrics_from_text(text: str) -> list[str]:
    metrics: list[str] = []
    for item in metric_mentions(text):
        m = item.get("metric")
        if m in ALL_METRICS and m not in metrics:
            metrics.append(m)
    lower = text.lower()
    for m, phrase in _METRIC_PHRASE.items():
        if phrase in lower and m not in metrics:
            metrics.append(m)
    for m, al_list in ALIASES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", lower) for a in al_list) and m not in metrics:
            metrics.append(m)
    return metrics


def extract_topic_from_text(text: str) -> str:
    matches = _TOPIC_RE.findall(text)
    if not matches:
        return ""
    # Preserve normalized topic words in appearance order
    seen: list[str] = []
    for m in matches:
        w = m.lower()
        if w not in seen:
            seen.append(w)
    return " ".join(seen)


def _format_fy_list(years: list[int]) -> str:
    if not years:
        return ""
    if len(years) == 1:
        return f"FY{years[0]}"
    if len(years) == 2:
        return f"FY{years[0]} and FY{years[1]}"
    return ", ".join(f"FY{y}" for y in years[:-1]) + f", and FY{years[-1]}"


def _compose_question(tickers: list[str], years: list[int], metrics: list[str], topic: str) -> str:
    t_str = " and ".join(tickers) if len(tickers) <= 2 else ", ".join(tickers)
    y_str = _format_fy_list(years)
    if metrics:
        m_str = " and ".join(_METRIC_PHRASE.get(m, m.replace("_", " ")) for m in metrics)
        return f"What was {t_str} {m_str}" + (f" in {y_str}?" if y_str else "?")
    if topic:
        t_clean = topic if "risk" in topic else f"{topic} disclosures"
        return f"What {t_clean} did {t_str} disclose" + (f" in {y_str}?" if y_str else "?")
    return f"Summarize key disclosures for {t_str}" + (f" in {y_str}." if y_str else ".")


def resolve_follow_up(
    message: str,
    last_context: dict | None,
    available_tickers: set[str],
    available_years: set[int],
    explicit_tickers: list[str] | None = None,
    explicit_years: list[int] | None = None,
    filing_scope: dict | None = None,
) -> ResolvedTurn:
    """Resolve user turn deterministically using bounded prior context without guessing."""
    msg = (message or "").strip()
    ctx = last_context or {}
    ctx_tickers = [t for t in ctx.get("tickers", []) if t in available_tickers]
    ctx_years = [int(y) for y in ctx.get("fiscal_years", []) if int(y) in available_years]
    ctx_metrics = [m for m in ctx.get("metrics", []) if m in ALL_METRICS]
    ctx_topic = str(ctx.get("topic") or "").strip()

    msg_tickers, outside_tickers = extract_tickers_from_text(msg, available_tickers)
    msg_years, year_issue = fiscal_year_scope(msg)
    msg_metrics = extract_metrics_from_text(msg)
    msg_topic = extract_topic_from_text(msg)
    has_pronoun = bool(_PRONOUN_RE.search(msg))
    is_followup_phrase = bool(_FOLLOWUP_INTRO_RE.search(msg))

    # 1. Domain/unsupported/period boundaries must run immediately before inheriting context
    unsup = unsupported_reason(msg)
    if unsup:
        return ResolvedTurn(
            action="unsupported",
            standalone_question=msg,
            tickers=msg_tickers or ctx_tickers,
            fiscal_years=msg_years or ctx_years,
            metrics_hint=[],
            topic_hint="",
            reason=unsup,
        )
    if year_issue:
        return ResolvedTurn(
            action="clarify",
            standalone_question=msg,
            tickers=msg_tickers or ctx_tickers,
            fiscal_years=msg_years or ctx_years,
            metrics_hint=[],
            topic_hint="",
            reason=year_issue,
        )
    operation_tickers = msg_tickers or ctx_tickers or [
        t for t in (explicit_tickers or []) if t in available_tickers
    ]
    operation_years = msg_years or ctx_years or [
        y for y in (explicit_years or []) if y in available_years
    ]
    operation_question = msg
    if not msg_metrics and not msg_topic and ctx_metrics:
        operation_question += " " + " ".join(_METRIC_PHRASE[m] for m in ctx_metrics)
    issue = unresolved_subrequest(msg) or unsupported_numeric_operation(
        operation_question, len(operation_tickers) * len(operation_years)
    )
    if issue:
        return ResolvedTurn(
            action="clarify",
            standalone_question=msg,
            tickers=operation_tickers,
            fiscal_years=operation_years,
            metrics_hint=[],
            topic_hint="",
            reason=issue,
        )
    if SUB_ANNUAL.search(msg):
        return ResolvedTurn(
            action="clarify",
            standalone_question=msg,
            tickers=msg_tickers or ctx_tickers,
            fiscal_years=msg_years or ctx_years,
            metrics_hint=[],
            topic_hint="",
            reason="FinSight indexes full-fiscal-year 10-K metrics only; quarterly or sub-annual figures are unsupported.",
        )
    narrative_req = bool(
        DOC_REQUEST.search(msg)
        or EXPLANATION.search(msg)
        or re.search(r"\b(risks?|disclosures?|competition|competitive)\b", msg, re.I)
    )
    if SUB_UNIT.search(msg) and (msg_metrics or not narrative_req):
        return ResolvedTurn(
            action="clarify",
            standalone_question=msg,
            tickers=msg_tickers or ctx_tickers,
            fiscal_years=msg_years or ctx_years,
            metrics_hint=[],
            topic_hint="",
            reason="FinSight supports consolidated whole-company metrics only; segment or division figures are not indexed.",
        )
    if NOT_INDEXED.search(msg):
        gap = NOT_INDEXED.search(msg).group(0)
        return ResolvedTurn(
            action="clarify",
            standalone_question=msg,
            tickers=msg_tickers or ctx_tickers,
            fiscal_years=msg_years or ctx_years,
            metrics_hint=[],
            topic_hint="",
            reason=f"'{gap}' is not a supported structured metric in the financial database.",
        )
    if outside_tickers:
        return ResolvedTurn(
            action="unsupported",
            standalone_question=msg,
            tickers=[],
            fiscal_years=[],
            metrics_hint=[],
            topic_hint="",
            reason=f"Requested company ({', '.join(outside_tickers)}) is outside the active research snapshot ({', '.join(sorted(available_tickers))}).",
        )

    # 2. Enforce locked filing scope strictly
    if filing_scope and filing_scope.get("doc_id"):
        locked_t = filing_scope["ticker"]
        locked_y = int(filing_scope["year"])
        if msg_tickers and set(msg_tickers) != {locked_t}:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=[locked_t],
                fiscal_years=[locked_y],
                metrics_hint=msg_metrics,
                topic_hint=msg_topic,
                reason=f"This chat is locked to {locked_t} FY{locked_y} ({filing_scope['doc_id']}). Start a general research chat to query {', '.join(msg_tickers)}.",
            )
        if msg_years and set(msg_years) != {locked_y}:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=[locked_t],
                fiscal_years=[locked_y],
                metrics_hint=msg_metrics,
                topic_hint=msg_topic,
                reason=f"This chat is locked to {locked_t} FY{locked_y} ({filing_scope['doc_id']}). Start a general research chat for other fiscal years.",
            )
        standalone = msg
        used_ctx = False
        if not msg_metrics and not msg_topic and is_followup_phrase:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=[locked_t],
                fiscal_years=[locked_y],
                metrics_hint=[],
                topic_hint="",
                reason=f"Clarify what metric or filing disclosure inside {locked_t} FY{locked_y} you want to inspect.",
            )
        if has_pronoun and not msg_tickers:
            standalone = f"In {locked_t} FY{locked_y}: {msg}"
            used_ctx = True
        return ResolvedTurn(
            action="filing_query",
            standalone_question=standalone,
            tickers=[locked_t],
            fiscal_years=[locked_y],
            metrics_hint=msg_metrics or ctx_metrics,
            topic_hint=msg_topic or ctx_topic,
            used_context=used_ctx,
        )

    # 3. Standalone query with explicit company + (metric or topic) goes straight through
    if msg_tickers and (msg_metrics or msg_topic):
        target_years = msg_years or [y for y in (explicit_years or []) if y in available_years] or ctx_years
        return ResolvedTurn(
            action="query",
            standalone_question=msg,
            tickers=msg_tickers,
            fiscal_years=target_years,
            metrics_hint=msg_metrics,
            topic_hint=msg_topic,
            used_context=False,
        )

    # 4. Pure follow-up cases requiring bounded context
    # Case 4a: Pronoun reference ("What about its risks?", "How much profit did it make?")
    if has_pronoun and not msg_tickers:
        if len(ctx_tickers) != 1:
            detail = (
                f"Previous context includes multiple companies ({', '.join(ctx_tickers)})."
                if len(ctx_tickers) > 1
                else "No prior company is established in this conversation."
            )
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=ctx_tickers,
                fiscal_years=msg_years or ctx_years,
                metrics_hint=msg_metrics,
                topic_hint=msg_topic,
                reason=f"{detail} Specify which company you are asking about.",
            )
        target_years = msg_years or ctx_years or ([max(available_years)] if available_years else [])
        resolved_metrics = msg_metrics or ([] if msg_topic else ctx_metrics)
        resolved_topic = msg_topic or ("" if msg_metrics else ctx_topic)
        if not resolved_metrics and not resolved_topic:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=ctx_tickers,
                fiscal_years=target_years,
                metrics_hint=[],
                topic_hint="",
                reason=f"Clarify which metric or filing disclosure you want for {ctx_tickers[0]}.",
            )
        return ResolvedTurn(
            action="query",
            standalone_question=msg if msg_metrics or msg_topic else _compose_question(ctx_tickers, target_years, resolved_metrics, resolved_topic),
            tickers=ctx_tickers,
            fiscal_years=target_years,
            metrics_hint=resolved_metrics,
            topic_hint=resolved_topic,
            used_context=True,
        )

    # Case 4b: Year-only follow-up ("What about 2023?", "And FY2022?")
    if msg_years and not msg_tickers and not msg_metrics and not msg_topic:
        target_tickers = ctx_tickers or [t for t in (explicit_tickers or []) if t in available_tickers]
        if not target_tickers or (not ctx_metrics and not ctx_topic):
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=target_tickers,
                fiscal_years=msg_years,
                metrics_hint=[],
                topic_hint="",
                reason="Specify which company and metric or filing topic you want for " + _format_fy_list(msg_years) + ".",
            )
        bad_years = [y for y in msg_years if y not in available_years]
        if bad_years:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=target_tickers,
                fiscal_years=msg_years,
                metrics_hint=ctx_metrics,
                topic_hint=ctx_topic,
                reason=f"Fiscal year(s) {', '.join(map(str, bad_years))} are outside the active snapshot ({', '.join(map(str, sorted(available_years)))}).",
            )
        return ResolvedTurn(
            action="query",
            standalone_question=_compose_question(target_tickers, msg_years, ctx_metrics, ctx_topic),
            tickers=target_tickers,
            fiscal_years=msg_years,
            metrics_hint=ctx_metrics,
            topic_hint=ctx_topic,
            used_context=True,
        )

    # Case 4c: Company-only follow-up ("What about Microsoft?", "And Alphabet?")
    if msg_tickers and not msg_metrics and not msg_topic and (is_followup_phrase or len(msg.split()) <= 5):
        if not ctx_metrics and not ctx_topic:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=msg_tickers,
                fiscal_years=msg_years or ctx_years,
                metrics_hint=[],
                topic_hint="",
                reason=f"Specify which metric or filing topic you want to analyze for {', '.join(msg_tickers)}.",
            )
        target_years = msg_years or ctx_years or ([max(available_years)] if available_years else [])
        return ResolvedTurn(
            action="query",
            standalone_question=_compose_question(msg_tickers, target_years, ctx_metrics, ctx_topic),
            tickers=msg_tickers,
            fiscal_years=target_years,
            metrics_hint=ctx_metrics,
            topic_hint=ctx_topic,
            used_context=True,
        )

    # Case 4d: Metric-only or topic-only follow-up ("And net income?", "What about supply chain risks?")
    if (msg_metrics or msg_topic) and not msg_tickers and (is_followup_phrase or len(msg.split()) <= 7):
        target_tickers = ctx_tickers or [t for t in (explicit_tickers or []) if t in available_tickers]
        if not target_tickers:
            return ResolvedTurn(
                action="clarify",
                standalone_question=msg,
                tickers=[],
                fiscal_years=msg_years or ctx_years,
                metrics_hint=msg_metrics,
                topic_hint=msg_topic,
                reason=f"Specify which company you are asking about. Available: {', '.join(sorted(available_tickers))}.",
            )
        target_years = msg_years or ctx_years or ([max(available_years)] if available_years else [])
        return ResolvedTurn(
            action="query",
            standalone_question=msg,
            tickers=target_tickers,
            fiscal_years=target_years,
            metrics_hint=msg_metrics,
            topic_hint=msg_topic,
            used_context=True,
        )

    # Case 4e: Standalone message that didn't trigger explicit follow-up rules (delegate directly to engine)
    target_tickers = msg_tickers or [t for t in (explicit_tickers or []) if t in available_tickers] or ctx_tickers
    target_years = msg_years or [y for y in (explicit_years or []) if y in available_years] or ctx_years
    return ResolvedTurn(
        action="query",
        standalone_question=msg,
        tickers=target_tickers,
        fiscal_years=target_years,
        metrics_hint=msg_metrics,
        topic_hint=msg_topic,
        used_context=False,
    )


def build_turn_summary(res: dict) -> str:
    """Create a concise deterministic summary string for persisted chat assistant turns."""
    status = res.get("status", "")
    if status in {"clarification_needed", "unsupported", "insufficient_evidence"}:
        missing = res.get("missing") or []
        return missing[0] if missing else f"Status: {status}."
    kind = res.get("dataset_kind")
    parts: list[str] = []
    ok_rows = [r for r in (res.get("table") or []) if r.get("status") == "ok"]
    if ok_rows:
        source = {
            "sec": "SEC XBRL data",
            "synthetic": "fictional demo data (not SEC-reported facts)",
        }.get(kind, "a snapshot with unconfirmed provenance")
        parts.append(f"Computed {len(ok_rows)} financial figure(s) from {source}.")
    claims = res.get("claims") or []
    if claims:
        source = {
            "sec": "Form 10-K",
            "synthetic": "fictional report",
        }.get(kind, "source")
        parts.append(f"Retrieved {len(claims)} source-linked {source} excerpt(s).")
    risks = res.get("risk_comparison") or []
    if risks:
        parts.append("Completed year-over-year risk disclosure excerpt comparison.")
    if kind == "synthetic":
        parts.insert(0, "Synthetic demo data; not real company disclosures.")
    return " ".join(parts) or "Analysis complete."


def updated_context_from_result(
    prev_context: dict | None,
    resolved: ResolvedTurn,
    result: dict,
) -> dict:
    """Advance context only on answered/partial responses; retain prior context otherwise."""
    prev = dict(prev_context or {})
    if result.get("status") not in {"answered", "partial"}:
        return prev
    scope = result.get("scope") or {}
    tickers = scope.get("tickers") or resolved.tickers or prev.get("tickers", [])
    years = scope.get("fiscal_years") or resolved.fiscal_years or prev.get("fiscal_years", [])
    mapped = [m.get("metric") for m in (result.get("mapped_metrics") or []) if m.get("metric")]
    metrics = mapped or resolved.metrics_hint or ([] if resolved.topic_hint else prev.get("metrics", []))
    topic = resolved.topic_hint or ("" if metrics else prev.get("topic", ""))
    return {
        "tickers": list(tickers),
        "fiscal_years": [int(y) for y in years],
        "metrics": list(dict.fromkeys(metrics)),
        "topic": topic,
    }
