"""Allowlisted deterministic financial screening and scoped qualitative disclosure review."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import math
from pathlib import Path
import uuid

from .common import load
from .facts import FactStore, compare
from .schemas import Query

DEFAULT_RULES_PATH = Path("configs/risk_checks.json")


def load_risk_rules(rules_path: Path | None = None) -> dict:
    p = rules_path or DEFAULT_RULES_PATH
    if not p.is_file():
        raise FileNotFoundError(f"Risk rules configuration not found: {p}")
    data = load(p)
    rules_by_id = {r["id"]: r for r in data.get("rules", [])}
    return {"rule_version": data.get("rule_version", "1.0.0"), "rules": data.get("rules", []), "by_id": rules_by_id}


def _validate_threshold(raw_val: float, rule: dict) -> Decimal:
    if not isinstance(raw_val, (int, float)) or isinstance(raw_val, bool) or not math.isfinite(raw_val):
        raise ValueError(f"Threshold for '{rule['id']}' must be a finite number.")
    min_t = float(rule.get("min_threshold", -1e6))
    max_t = float(rule.get("max_threshold", 1e6))
    if raw_val < min_t or raw_val > max_t:
        raise ValueError(f"Threshold for '{rule['id']}' must be between {min_t} and {max_t}.")
    try:
        return Decimal(str(raw_val))
    except InvalidOperation as e:
        raise ValueError(f"Invalid decimal threshold for '{rule['id']}'.") from e


def evaluate_numeric_rule(row: dict, rule: dict, threshold: Decimal) -> tuple[str, str]:
    """Evaluate a single numeric cell deterministically without rounding surprises."""
    if row.get("status") != "ok" or row.get("value") is None:
        return "insufficient_evidence", row.get("reason") or "Required financial facts unavailable"
    if row.get("unit") != rule.get("unit"):
        return "insufficient_evidence", f"Unit mismatch: expected {rule.get('unit')}, got {row.get('unit')}"
    try:
        observed = Decimal(str(row["value"]))
    except InvalidOperation:
        return "insufficient_evidence", "Non-numeric observed value"

    comp = rule.get("comparator", "lt")
    if comp == "lt":
        triggered = observed < threshold
    elif comp == "lte":
        triggered = observed <= threshold
    elif comp == "gt":
        triggered = observed > threshold
    elif comp == "gte":
        triggered = observed >= threshold
    else:
        raise ValueError(f"Unsupported comparator: {comp}")

    return ("flagged" if triggered else "pass"), ""


def screen_numeric(
    snapshot_path: Path,
    manifest: dict,
    tickers: list[str],
    fiscal_year: int,
    check_ids: list[str] | None = None,
    thresholds: dict[str, float] | None = None,
    rules_path: Path | None = None,
) -> dict:
    """Run deterministic financial threshold checks across 1-5 companies for a single fiscal year."""
    cfg = load_risk_rules(rules_path)
    by_id = cfg["by_id"]
    numeric_rules = [r for r in cfg["rules"] if r["kind"] == "numeric"]

    if check_ids:
        unknown = [cid for cid in check_ids if cid not in by_id or by_id[cid]["kind"] != "numeric"]
        if unknown:
            raise ValueError(f"Unknown numeric check ID(s): {', '.join(unknown)}")
        selected_rules = [by_id[cid] for cid in check_ids]
    else:
        selected_rules = numeric_rules

    if thresholds:
        unknown_t = [k for k in thresholds if k not in by_id or by_id[k]["kind"] != "numeric"]
        if unknown_t:
            raise ValueError(f"Thresholds provided for unknown numeric check(s): {', '.join(unknown_t)}")

    avail_tickers = {d["ticker"] for d in manifest.get("documents", [])}
    avail_years = {d["fiscal_year"] for d in manifest.get("documents", [])}
    clean_tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    if not clean_tickers or not set(clean_tickers) <= avail_tickers:
        raise ValueError(f"Invalid tickers. Available: {', '.join(sorted(avail_tickers))}")
    if fiscal_year not in avail_years:
        raise ValueError(f"Invalid fiscal year {fiscal_year}. Available: {', '.join(map(str, sorted(avail_years)))}")

    resolved_thresholds = {
        r["id"]: _validate_threshold(
            thresholds[r["id"]] if thresholds and r["id"] in thresholds else r["default_threshold"],
            r,
        )
        for r in selected_rules
    }

    metrics = [r["metric"] for r in selected_rules]
    store = FactStore(snapshot_path, manifest)
    rows, calcs, evidence, _ = compare(store, clean_tickers, [fiscal_year], metrics)
    row_lookup = {(r["ticker"], r["metric"]): r for r in rows}

    results = []
    for t in clean_tickers:
        for r in selected_rules:
            thresh = resolved_thresholds[r["id"]]
            row = row_lookup.get((t, r["metric"]), {"status": "missing", "reason": "Metric not computed"})
            status, reason = evaluate_numeric_rule(row, r, thresh)
            unit_suffix = "%" if r["unit"] == "percent" else ("x" if r["unit"] == "ratio" else "")
            results.append(
                {
                    "ticker": t,
                    "fiscal_year": fiscal_year,
                    "check_id": r["id"],
                    "kind": "numeric",
                    "metric": r["metric"],
                    "status": status,
                    "observed_value": row.get("value") if row.get("status") == "ok" else None,
                    "unit": r["unit"],
                    "threshold": str(thresh),
                    "threshold_label": f"< {thresh}{unit_suffix}",
                    "period_end": row.get("period_end"),
                    "reason": reason or row.get("reason") or "",
                    "evidence_ids": row.get("evidence_ids", []),
                }
            )

    return {
        "screening_id": uuid.uuid4().hex[:16],
        "kind": "numeric",
        "dataset_kind": manifest["kind"],
        "snapshot_id": manifest["snapshot_id"],
        "rule_version": cfg["rule_version"],
        "tickers": clean_tickers,
        "fiscal_year": fiscal_year,
        "thresholds": {k: str(v) for k, v in resolved_thresholds.items()},
        "results": results,
        "calculations": calcs,
        "citations": list(evidence.values()),
    }


def screen_disclosure(
    engine,
    manifest: dict,
    tickers: list[str],
    fiscal_year: int,
    check_id: str,
    rules_path: Path | None = None,
) -> dict:
    """Run an opt-in scoped Item 1A disclosure review across 1-2 companies for 1 topic."""
    cfg = load_risk_rules(rules_path)
    rule = cfg["by_id"].get(check_id)
    if not rule or rule["kind"] != "disclosure":
        raise ValueError(f"Unknown disclosure check ID: {check_id}")

    avail_tickers = {d["ticker"] for d in manifest.get("documents", [])}
    avail_years = {d["fiscal_year"] for d in manifest.get("documents", [])}
    clean_tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    if not clean_tickers or len(clean_tickers) > 2 or not set(clean_tickers) <= avail_tickers:
        raise ValueError("Disclosure screening supports 1 to 2 companies from the active snapshot.")
    if fiscal_year not in avail_years:
        raise ValueError(f"Invalid fiscal year {fiscal_year}.")

    results = []
    citations_by_id = {}
    for t in clean_tickers:
        q_text = rule["question_template"].format(ticker=t, year=fiscal_year)
        try:
            res = engine.query(Query(question=q_text, tickers=[t], fiscal_years=[fiscal_year], mode="agentic"))
            claims = res.get("claims", [])
            for c in res.get("citations", []):
                citations_by_id[c["id"]] = c
            # A qualitative disclosure check NEVER returns 'pass'; either 'review' or 'insufficient_evidence'.
            status = "review" if claims else "insufficient_evidence"
            results.append(
                {
                    "ticker": t,
                    "fiscal_year": fiscal_year,
                    "check_id": rule["id"],
                    "kind": "disclosure",
                    "status": status,
                    "threshold_label": "Manual disclosure review",
                    "claims": claims,
                    "evidence_ids": [eid for cl in claims for eid in cl.get("evidence_ids", [])],
                    "missing": res.get("missing", []),
                }
            )
        except Exception as e:
            results.append(
                {
                    "ticker": t,
                    "fiscal_year": fiscal_year,
                    "check_id": rule["id"],
                    "kind": "disclosure",
                    "status": "error",
                    "threshold_label": "Manual disclosure review",
                    "claims": [],
                    "evidence_ids": [],
                    "missing": [f"Execution error: {type(e).__name__}"],
                }
            )

    return {
        "screening_id": uuid.uuid4().hex[:16],
        "kind": "disclosure",
        "dataset_kind": manifest["kind"],
        "snapshot_id": manifest["snapshot_id"],
        "rule_version": cfg["rule_version"],
        "tickers": clean_tickers,
        "fiscal_year": fiscal_year,
        "check_id": rule["id"],
        "results": results,
        "citations": list(citations_by_id.values()),
    }
