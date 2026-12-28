"""Validated research memo assembly, evidence provenance checks, and Markdown rendering."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .facts import ALL_METRICS, FactStore, compare

DEFAULT_MEMO_METRICS = [
    "revenue",
    "operating_income",
    "net_income",
    "operating_margin_pct",
    "net_margin_pct",
    "current_ratio",
    "operating_cash_flow",
]

TEMPLATE_LABELS = {
    "company_brief": "Company Research Brief",
    "peer_comparison": "Peer Comparison Brief",
}


def validate_memo_scope(
    template: str,
    tickers: list[str],
    fiscal_years: list[int],
    metrics: list[str],
    manifest: dict,
) -> tuple[list[str], list[int], list[str]]:
    """Validate template, issuer count, fiscal year cap, and snapshot membership."""
    clean_tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    clean_years = sorted(set(fiscal_years))
    clean_metrics = list(dict.fromkeys(m.strip() for m in metrics if m.strip())) or list(DEFAULT_MEMO_METRICS)

    if template == "company_brief" and len(clean_tickers) != 1:
        raise ValueError("Company Research Brief requires exactly 1 company.")
    if template == "peer_comparison" and len(clean_tickers) != 2:
        raise ValueError("Peer Comparison Brief requires exactly 2 companies.")
    if not (1 <= len(clean_years) <= 3):
        raise ValueError("Select 1 to 3 fiscal years.")
    if len(clean_tickers) * len(clean_years) > 6:
        raise ValueError("Memo scope supports at most 6 company/year pairs.")

    avail_tickers = {d["ticker"] for d in manifest.get("documents", [])}
    avail_years = {d["fiscal_year"] for d in manifest.get("documents", [])}
    if not set(clean_tickers) <= avail_tickers:
        raise ValueError(f"Unsupported company in active snapshot. Available: {', '.join(sorted(avail_tickers))}")
    if not set(clean_years) <= avail_years:
        raise ValueError(f"Unsupported fiscal year in active snapshot. Available: {', '.join(map(str, sorted(avail_years)))}")
    if not set(clean_metrics) <= ALL_METRICS:
        raise ValueError("Requested metrics include an unsupported metric.")

    return clean_tickers, clean_years, clean_metrics


def period_ends_for_scope(manifest: dict, tickers: list[str], fiscal_years: list[int]) -> list[dict]:
    out = []
    for d in manifest.get("documents", []):
        if d["ticker"] in tickers and d["fiscal_year"] in fiscal_years:
            out.append(
                {
                    "ticker": d["ticker"],
                    "company": d.get("company"),
                    "fiscal_year": d["fiscal_year"],
                    "period_end": d.get("period_end"),
                    "doc_id": d["doc_id"],
                    "source_url": d.get("source_url"),
                }
            )
    return sorted(out, key=lambda x: (x["ticker"], x["fiscal_year"]))


def build_analytics_payload(
    snapshot_path: Path,
    manifest: dict,
    tickers: list[str],
    fiscal_years: list[int],
    metrics: list[str],
) -> dict:
    """Compute server-verified financial rows, calculations, and fact citations directly from FactStore."""
    store = FactStore(snapshot_path, manifest)
    rows, calcs, evidence, _ = compare(store, tickers, fiscal_years, metrics)
    return {
        "tickers": tickers,
        "years": fiscal_years,
        "metrics": metrics,
        "rows": rows,
        "calculations": calcs,
        "citations": list(evidence.values()),
    }


def build_verified_query_payload(
    app_store,
    request_id: str,
    active_snapshot_id: str,
    active_fingerprint: str,
    active_kind: str,
    memo_scope: dict,
    user_id: str | None = None,
) -> dict:
    """Attach a server-cached query result only if owner, snapshot, dataset kind, and scope match."""
    cached = app_store.get_cached_query_result(request_id, user_id=user_id)
    if not cached:
        raise KeyError("Research request ID not found or expired in server cache. Re-run the query first.")
    if (
        cached["snapshot_id"] != active_snapshot_id
        or cached["snapshot_fingerprint"] != active_fingerprint
        or cached["dataset_kind"] != active_kind
    ):
        raise ValueError("Cannot attach finding from a different snapshot or dataset kind.")
    res = cached["payload"]
    res_tickers = set(res.get("scope", {}).get("tickers", []))
    res_years = set(res.get("scope", {}).get("fiscal_years", []))
    memo_tickers = set(memo_scope.get("tickers", []))
    memo_years = set(memo_scope.get("fiscal_years", []))
    if not res_tickers or not res_years:
        raise ValueError("Cannot attach an unresolved or out-of-scope query result without company/year scope.")
    if not (res_tickers <= memo_tickers and res_years <= memo_years):
        raise ValueError("Query scope exceeds memo companies or fiscal years.")
    return {
        "request_id": res.get("request_id"),
        "question": res.get("question_text") or (res.get("filing_scope", {}) or {}).get("question") or "",
        "status": res.get("status"),
        "intent": res.get("intent"),
        "scope": res.get("scope", {}),
        "filing_scope": res.get("filing_scope"),
        "table": res.get("table", []),
        "calculations": res.get("calculations", []),
        "claims": res.get("claims", []),
        "risk_comparison": res.get("risk_comparison", []),
        "missing": res.get("missing", []),
        "limitations": res.get("limitations", []),
        "citations": res.get("citations", []),
    }


def build_verified_screening_payload(
    app_store,
    screening_id: str,
    active_snapshot_id: str,
    active_fingerprint: str,
    active_kind: str,
    memo_scope: dict,
    user_id: str | None = None,
) -> dict:
    """Attach a server-cached risk screening result only if owner, snapshot, and scope match."""
    cached = app_store.get_cached_screening_result(screening_id, user_id=user_id)
    if not cached:
        raise KeyError("Screening result ID not found or expired in server cache. Re-run screening first.")
    if (
        cached["snapshot_id"] != active_snapshot_id
        or cached["snapshot_fingerprint"] != active_fingerprint
        or cached["dataset_kind"] != active_kind
    ):
        raise ValueError("Cannot attach screening finding from a different snapshot or dataset kind.")
    payload = cached["payload"]
    sc_tickers = set(payload.get("tickers", []))
    sc_years = {int(payload["fiscal_year"])} if payload.get("fiscal_year") else set(payload.get("years", []))
    memo_tickers = set(memo_scope.get("tickers", []))
    memo_years = set(memo_scope.get("fiscal_years", []))
    if not (sc_tickers <= memo_tickers and sc_years <= memo_years):
        raise ValueError("Screening scope exceeds memo companies or fiscal years.")
    return payload


def deduplicate_citations(items: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for item in items:
        payload = item.get("payload", {})
        for cit in payload.get("citations", []):
            cid = cit.get("id")
            if cid and cid not in seen:
                seen[cid] = cit
    return list(seen.values())


def render_memo_markdown(memo: dict) -> str:
    """Render a deterministic UTF-8 Markdown research deliverable from frozen stored memo data."""
    scope = memo.get("scope", {})
    tickers = scope.get("tickers", [])
    years = scope.get("fiscal_years", [])
    period_ends = scope.get("period_ends", [])
    items = memo.get("items", [])
    citations = deduplicate_citations(items)

    lines: list[str] = []
    lines.append(f"# {memo['title']}")
    lines.append("")
    kind = memo.get("dataset_kind")
    if kind == "synthetic":
        lines.append("> **Synthetic demo data:** All issuers, financial figures and source reports are fictional test fixtures, not actual SEC filings.")
        lines.append("")
    elif kind != "sec":
        lines.append("> **Provenance unconfirmed:** Do not interpret this report as SEC-verified financial data.")
        lines.append("")
    lines.append(f"- **Template:** {TEMPLATE_LABELS.get(memo['template'], memo['template'])}")
    lines.append(f"- **Snapshot:** `{memo['snapshot_id']}` ({memo['dataset_kind']})")
    lines.append(f"- **Snapshot Fingerprint:** `{memo['snapshot_fingerprint']}`")
    lines.append(f"- **Generated / Updated:** {memo['updated_at']}")
    lines.append(f"- **Exported At:** {datetime.now(timezone.utc).isoformat()}")
    if memo.get("tags"):
        lines.append(f"- **Tags:** {', '.join(memo['tags'])}")
    lines.append("")

    lines.append("## 1. Scope & Covered Fiscal Periods")
    lines.append(f"- **Companies:** {', '.join(tickers)}")
    lines.append(f"- **Fiscal Years:** {', '.join(f'FY{y}' for y in years)}")
    if period_ends:
        lines.append("")
        lines.append("| Company | Fiscal Year | Period End | " + ("Accession" if kind == "sec" else "Document ID") + " (`doc_id`) |")
        lines.append("|---|---|---|---|")
        for p in period_ends:
            lines.append(f"| {p['ticker']} | FY{p['fiscal_year']} | {p.get('period_end') or '—'} | `{p.get('doc_id')}` |")
    lines.append("")

    analytics_items = [it for it in items if it["item_type"] == "analytics_snapshot"]
    query_items = [it for it in items if it["item_type"] == "query_result"]
    screening_items = [it for it in items if it["item_type"] == "screening_result"]

    lines.append("## 2. Financial Metrics & Ratio Lineage")
    rows_seen = False
    for it in analytics_items + query_items:
        rows = it["payload"].get("rows") or it["payload"].get("table") or []
        if not rows:
            continue
        rows_seen = True
        lines.append("| Company | FY | Metric | Value | Unit | Status | Period End |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in rows:
            val = r.get("value") if r.get("status") == "ok" else "N/A"
            lines.append(
                f"| {r.get('ticker')} | FY{r.get('fiscal_year')} | `{r.get('metric')}` | {val} | {r.get('unit') or ''} | {r.get('status')} | {r.get('period_end') or '—'} |"
            )
        calcs = it["payload"].get("calculations", [])
        if calcs:
            lines.append("")
            lines.append("### Calculation Formulas")
            for c in calcs:
                lines.append(f"- **{c['ticker']} FY{c['fiscal_year']} `{c['metric']}` = {c['value']} ({c['unit']})**: `{c['formula']}`")
        lines.append("")
    if not rows_seen:
        lines.append("_No verified financial tables attached._")
        lines.append("")

    lines.append("## 3. Evidence-Linked Research Findings")
    if query_items:
        for idx, it in enumerate(query_items, 1):
            p = it["payload"]
            q_label = p.get("question") or f"Research Request `{it.get('source_request_id')}`"
            lines.append(f"### Finding {idx}: {q_label}")
            lines.append(f"- **Status:** `{p.get('status')}` | **Intent:** `{p.get('intent')}`")
            for cl in p.get("claims", []):
                lines.append(f"> \"{cl['text']}\" — *{cl['ticker']} FY{cl['fiscal_year']}* (evidence: `{', '.join(cl.get('evidence_ids', []))}`)")
            for rc in p.get("risk_comparison", []):
                lines.append(f"- **Disclosure Excerpt Comparison ({rc['ticker']})**: {rc['assessment']} — _{rc['qualification']}_")
            for miss in p.get("missing", []):
                lines.append(f"- **Notice / Missing Evidence:** {miss}")
            lines.append("")
    else:
        lines.append("_No qualitative research findings attached._")
        lines.append("")

    if screening_items:
        lines.append("## 4. Financial Screening & Disclosure Review Findings")
        for idx, it in enumerate(screening_items, 1):
            p = it["payload"]
            lines.append(f"### Screening Run {idx} (Rule Set v{p.get('rule_version', '1')})")
            lines.append("| Company | FY | Check | Status | Observed | Threshold |")
            lines.append("|---|---|---|---|---|---|")
            for row in p.get("results", []):
                obs = f"{row.get('observed_value')} {row.get('unit') or ''}".strip() if row.get("observed_value") is not None else "N/A"
                lines.append(
                    f"| {row.get('ticker')} | FY{row.get('fiscal_year')} | {row.get('check_id')} | **{row.get('status')}** | {obs} | {row.get('threshold_label') or 'Qualitative review'} |"
                )
            lines.append("")

    lines.append("## 5. Analyst Notes (Author Commentary)")
    lines.append(memo.get("notes", "").strip() or "_No analyst commentary recorded._")
    lines.append("")

    lines.append("## 6. Limitations & Scope Disclaimer")
    lines.append(
        "- Historical SEC filings only; research and analytical support, not investment advice, legal compliance certification, or live pricing."
        if kind == "sec"
        else "- Demonstration/research support only; not investment advice, legal compliance certification, or live pricing."
    )
    lines.append("- Fiscal years may end on issuer-specific calendar dates; filing disclosures reflect reported risks rather than realized outcomes.")
    lines.append("")

    lines.append("## 7. Referenced Filings & Sources Appendix")
    if citations:
        for cit in citations:
            loc = cit.get("locator") or cit.get("section") or cit.get("kind")
            url = cit.get("source_url") or ""
            lines.append(f"- `{cit['id']}` | **{cit['ticker']} FY{cit['fiscal_year']}** ({cit['kind']}) — {loc} {f'— {url}' if url else ''}")
    else:
        lines.append("_No citations attached._")
    lines.append("")
    return "\n".join(lines)
