"""Tests for deterministic financial screening and qualitative disclosure review (F4)."""
from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.demo import init_demo
from finsight.retrieval import build_index
from finsight.screening import evaluate_numeric_rule, load_risk_rules


def _make_demo_home(tmp_path):
    snap = tmp_path / "demo"
    init_demo(snap)
    build_index(snap, "hash", "cpu")
    return tmp_path


def test_deterministic_threshold_boundaries_and_unit_checks():
    cfg = load_risk_rules()
    liq = cfg["by_id"]["liquidity"]
    rev = cfg["by_id"]["revenue_decline"]

    # Exact equality is NOT flagged for strict < check
    assert evaluate_numeric_rule({"status": "ok", "value": "1.00", "unit": "ratio"}, liq, Decimal("1.0"))[0] == "pass"
    assert evaluate_numeric_rule({"status": "ok", "value": "0.99", "unit": "ratio"}, liq, Decimal("1.0"))[0] == "flagged"
    assert evaluate_numeric_rule({"status": "ok", "value": "1.20", "unit": "ratio"}, liq, Decimal("1.0"))[0] == "pass"

    assert evaluate_numeric_rule({"status": "ok", "value": "0.00", "unit": "percent"}, rev, Decimal("0.0"))[0] == "pass"
    assert evaluate_numeric_rule({"status": "ok", "value": "-2.50", "unit": "percent"}, rev, Decimal("0.0"))[0] == "flagged"

    # Missing data & unit mismatch -> insufficient_evidence
    assert evaluate_numeric_rule({"status": "missing", "reason": "No denominator"}, liq, Decimal("1.0"))[0] == "insufficient_evidence"
    assert evaluate_numeric_rule({"status": "ok", "value": "1.50", "unit": "USD"}, liq, Decimal("1.0"))[0] == "insufficient_evidence"


def test_screening_endpoints_and_memo_attachment(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"
    client = TestClient(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db))
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "analyst@example.com", "password": "Password123!", "display_name": "Analyst"},
    )
    assert reg.status_code == 200
    client.headers.update({"X-CSRF-Token": reg.json()["csrf_token"]})

    rules_res = client.get("/api/v1/screening/rules")
    assert rules_res.status_code == 200
    assert {r["id"] for r in rules_res.json()["rules"]} == {
        "liquidity",
        "revenue_decline",
        "cyber",
        "regulatory",
        "supply_chain",
    }

    uni = client.get("/api/v1/universe").json()
    tickers = [c["ticker"] for c in uni["companies"]]
    years = sorted(y["year"] for y in uni["companies"][0]["years"])
    earliest_y = years[0]
    latest_y = years[-1]

    # Earliest year has no prior year for revenue_growth_pct -> insufficient_evidence
    num_early = client.post(
        "/api/v1/screening/numeric",
        json={"tickers": [tickers[0]], "fiscal_year": earliest_y},
    )
    assert num_early.status_code == 200
    rev_early = next(r for r in num_early.json()["results"] if r["check_id"] == "revenue_decline")
    assert rev_early["status"] == "insufficient_evidence"

    # Latest year evaluates all companies cleanly
    num_late = client.post(
        "/api/v1/screening/numeric",
        json={"tickers": tickers, "fiscal_year": latest_y, "thresholds": {"liquidity": 1.0, "revenue_decline": 0.0}},
    )
    assert num_late.status_code == 200
    body = num_late.json()
    assert len(body["results"]) == len(tickers) * 2
    assert all(r["status"] in {"pass", "flagged", "insufficient_evidence"} for r in body["results"])

    # Invalid thresholds and >2 tickers on disclosure check fail cleanly
    assert (
        client.post(
            "/api/v1/screening/numeric",
            json={"tickers": [tickers[0]], "fiscal_year": latest_y, "thresholds": {"liquidity": 999.0}},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/screening/disclosure",
            json={"tickers": tickers[:3], "fiscal_year": latest_y, "check_id": "cyber"},
        ).status_code
        == 422
    )

    # Disclosure drill-down never returns 'pass'
    disc = client.post(
        "/api/v1/screening/disclosure",
        json={"tickers": [tickers[0]], "fiscal_year": latest_y, "check_id": "supply_chain"},
    )
    assert disc.status_code == 200
    for row in disc.json()["results"]:
        assert row["status"] in {"review", "insufficient_evidence"}
        assert row["status"] != "pass"

    # Create single-company memo and enforce strict scope matching when attaching screening runs
    memo = client.post(
        "/api/v1/memos",
        json={
            "title": "Screened Memo",
            "template": "company_brief",
            "tickers": [tickers[0]],
            "fiscal_years": [latest_y],
        },
    ).json()

    # Reject attaching a multi-company screening run to a single-company memo
    rejected = client.post(
        f"/api/v1/memos/{memo['id']}/items",
        json={"item_type": "screening_result", "source_request_id": body["screening_id"]},
    )
    assert rejected.status_code == 400

    # Attaching the matching single-company disclosure screening succeeds
    attached = client.post(
        f"/api/v1/memos/{memo['id']}/items",
        json={"item_type": "screening_result", "source_request_id": disc.json()["screening_id"]},
    )
    assert attached.status_code == 200
    assert any(it["item_type"] == "screening_result" for it in attached.json()["items"])
