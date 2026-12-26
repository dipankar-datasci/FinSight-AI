"""Tests for conversational copilot persistence and >=15 bounded follow-up resolution cases (F12)."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.conversations import resolve_follow_up
from finsight.demo import init_demo
from finsight.retrieval import build_index


def _make_demo_home(tmp_path):
    snap = tmp_path / "demo"
    init_demo(snap)
    build_index(snap, "hash", "cpu")
    return tmp_path


def _auth_client(app, register: bool = True):
    c = TestClient(app)
    ep = "/api/v1/auth/register" if register else "/api/v1/auth/login"
    body = (
        {"email": "analyst@example.com", "password": "Password123!", "display_name": "Analyst"}
        if register
        else {"email": "analyst@example.com", "password": "Password123!"}
    )
    res = c.post(ep, json=body)
    assert res.status_code == 200
    c.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})
    return c


def test_followup_resolver_15_plus_independent_cases():
    """Verify >=15 independent multi-turn reference, override, boundary, lock, and ambiguity cases."""
    avail_tickers = {"AAPL", "MSFT", "GOOGL", "AMZN", "META"}
    avail_years = {2022, 2023, 2024}

    ctx_aapl_24 = {"tickers": ["AAPL"], "fiscal_years": [2024], "metrics": ["revenue"], "topic": ""}
    ctx_multi = {"tickers": ["AAPL", "MSFT"], "fiscal_years": [2024], "metrics": ["operating_margin_pct"], "topic": ""}
    filing_lock = {"doc_id": "0000320193-24-000123", "ticker": "AAPL", "year": 2024}

    # 1. Year swap preserves company & metric
    r1 = resolve_follow_up("What about 2023?", ctx_aapl_24, avail_tickers, avail_years)
    assert r1.action == "query" and r1.tickers == ["AAPL"] and r1.fiscal_years == [2023] and "revenue" in r1.standalone_question.lower()

    # 2. Metric swap preserves company & year
    r2 = resolve_follow_up("And net income?", ctx_aapl_24, avail_tickers, avail_years)
    assert r2.action == "query" and r2.tickers == ["AAPL"] and r2.fiscal_years == [2024] and "net income" in r2.standalone_question.lower()

    # 3. Company swap preserves year & metric
    r3 = resolve_follow_up("What about Microsoft?", ctx_aapl_24, avail_tickers, avail_years)
    assert r3.action == "query" and r3.tickers == ["MSFT"] and r3.fiscal_years == [2024] and "revenue" in r3.standalone_question.lower()

    # 4. Single-company pronoun disclosure resolves deterministically
    r4 = resolve_follow_up("What about its supply chain risks?", ctx_aapl_24, avail_tickers, avail_years)
    assert r4.action == "query" and r4.tickers == ["AAPL"] and r4.fiscal_years == [2024] and "supply chain" in r4.standalone_question.lower()

    # 5. Ambiguous pronoun after 2-company turn MUST clarify
    r5 = resolve_follow_up("What about its risks?", ctx_multi, avail_tickers, avail_years)
    assert r5.action == "clarify" and "multiple companies" in r5.reason.lower()

    # 6. Fresh chat without context MUST clarify instead of guessing
    r6 = resolve_follow_up("What about 2023?", {}, avail_tickers, avail_years)
    assert r6.action == "clarify"

    # 7. Fresh chat metric fragment clarifies instead of borrowing from another chat
    r7 = resolve_follow_up("And operating margin?", {}, avail_tickers, avail_years)
    assert r7.action == "clarify"

    # 8. Quarterly boundary inside follow-up rejects safely
    r8 = resolve_follow_up("And Q2?", ctx_aapl_24, avail_tickers, avail_years)
    assert r8.action == "clarify" and "quarterly" in r8.reason.lower()

    # 9. Segment boundary inside follow-up rejects safely
    r9 = resolve_follow_up("What about AWS segment revenue?", ctx_aapl_24, avail_tickers, avail_years)
    assert r9.action == "clarify" and "segment" in r9.reason.lower()

    # 10. Unindexed metric inside follow-up rejects safely
    r10 = resolve_follow_up("And EBITDA?", ctx_aapl_24, avail_tickers, avail_years)
    assert r10.action == "clarify"

    # 11. Forecast/live advice rejects as unsupported
    r11 = resolve_follow_up("Should I buy Apple stock tomorrow?", ctx_aapl_24, avail_tickers, avail_years)
    assert r11.action == "unsupported"

    # 12. Outside-snapshot company rejects cleanly
    r12 = resolve_follow_up("What about Nvidia?", ctx_aapl_24, avail_tickers, avail_years)
    assert r12.action == "unsupported" and "outside" in r12.reason.lower()

    # 13. Missing year inside snapshot clarifies
    r13 = resolve_follow_up("What about 2019?", ctx_aapl_24, avail_tickers, avail_years)
    assert r13.action == "clarify" and "2019" in r13.reason

    # 14. Explicit multi-year follow-up replaces years cleanly
    r14 = resolve_follow_up("What about FY2022 and FY2023?", ctx_aapl_24, avail_tickers, avail_years)
    assert r14.action == "query" and r14.fiscal_years == [2022, 2023] and r14.tickers == ["AAPL"]

    # 15. Filing-locked chat permits in-scope turn and blocks company/year switches
    r15_ok = resolve_follow_up("What cybersecurity risks did it disclose?", ctx_aapl_24, avail_tickers, avail_years, filing_scope=filing_lock)
    assert r15_ok.action == "filing_query" and r15_ok.tickers == ["AAPL"] and r15_ok.fiscal_years == [2024]

    r16_bad_co = resolve_follow_up("What about Microsoft?", ctx_aapl_24, avail_tickers, avail_years, filing_scope=filing_lock)
    assert r16_bad_co.action == "clarify" and "locked" in r16_bad_co.reason.lower()

    r17_bad_yr = resolve_follow_up("What about 2023?", ctx_aapl_24, avail_tickers, avail_years, filing_scope=filing_lock)
    assert r17_bad_yr.action == "clarify" and "locked" in r17_bad_yr.reason.lower()


def test_conversation_persistence_idempotency_snapshot_guard_and_memo_attach(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"

    c1 = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=True)
    uni = c1.get("/api/v1/universe").json()
    t0 = uni["companies"][0]["ticker"]
    t1 = uni["companies"][1]["ticker"]
    years = sorted(y["year"] for y in uni["companies"][0]["years"])[-2:]

    conv = c1.post("/api/v1/conversations", json={"title": "New Research Chat", "tickers": [t0], "fiscal_years": [years[-1]]}).json()
    cid = conv["id"]

    # Turn 1: explicit question + duplicate client_turn_id retry must stay idempotent
    m1 = c1.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"message": f"What was {t0} revenue in FY{years[-1]}?", "client_turn_id": "turn-001"},
    )
    assert m1.status_code == 200
    assert len(m1.json()["messages"]) == 2
    m1_dup = c1.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"message": f"What was {t0} revenue in FY{years[-1]}?", "client_turn_id": "turn-001"},
    )
    assert m1_dup.status_code == 200
    assert len(m1_dup.json()["messages"]) == 2

    # Turn 2: year swap recomputes from facts (never fabricates from turn 1)
    m2 = c1.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"message": f"What about {years[0]}?", "client_turn_id": "turn-002"},
    )
    assert m2.status_code == 200
    b2 = m2.json()
    assert len(b2["messages"]) == 4
    last_turn = b2["messages"][-1]
    assert last_turn["payload"]["status"] == "answered"
    assert last_turn["payload"]["scope"]["fiscal_years"] == [years[0]]
    req_id_2 = last_turn["request_id"]

    # Turn 3: unsupported request retains prior valid context so Turn 4 still works
    m3 = c1.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"message": "Should I buy stock tomorrow?", "client_turn_id": "turn-003"},
    )
    assert m3.status_code == 200
    assert m3.json()["messages"][-1]["status"] == "unsupported"
    assert m3.json()["last_context"]["tickers"] == [t0]
    assert m3.json()["last_context"]["fiscal_years"] == [years[0]]

    # Turn 4: metric swap uses retained valid context (not the unsupported turn)
    m4 = c1.post(
        f"/api/v1/conversations/{cid}/messages",
        json={"message": "And net income?", "client_turn_id": "turn-004"},
    )
    assert m4.status_code == 200
    assert m4.json()["messages"][-1]["payload"]["table"][0]["metric"] == "net_income"

    # Rename & attach turn result to user's own memo
    assert c1.patch(f"/api/v1/conversations/{cid}", json={"title": f"{t0} & {t1} Thread"}).status_code == 200
    memo = c1.post(
        "/api/v1/memos",
        json={"title": "Chat Memo", "template": "company_brief", "tickers": [t0], "fiscal_years": years, "source_request_id": req_id_2},
    )
    assert memo.status_code == 200

    # Simulate restart and verify conversation & messages persist
    c2 = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=False)
    reopened = c2.get(f"/api/v1/conversations/{cid}").json()
    assert reopened["title"] == f"{t0} & {t1} Thread"
    assert len(reopened["messages"]) == 8

    # Simulate snapshot fingerprint change -> read-only historical notice, 409 on append
    manifest_path = home / "demo" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["snapshot_id"] = "demo_v2"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    c3 = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=False)
    hist = c3.get(f"/api/v1/conversations/{cid}").json()
    assert hist["is_historical_snapshot"] is True
    assert c3.post(f"/api/v1/conversations/{cid}/messages", json={"message": "And revenue?"}).status_code == 409

    # Delete conversation
    assert c3.delete(f"/api/v1/conversations/{cid}").status_code == 200
    assert c3.get(f"/api/v1/conversations/{cid}").status_code == 404
