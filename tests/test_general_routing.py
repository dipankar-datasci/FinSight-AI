"""Task-list routing contract tests; mocks do not measure model understanding."""
import unittest
from types import SimpleNamespace
from finsight.general_routing import GeneralProposal, route_general

SCOPE = {"tickers": ["AMZN"], "fiscal_years": [2024],
         "filings": [{"ticker": "AMZN", "company": "Amazon", "fiscal_year": 2024}]}

class FakeMapper:
    def __init__(self, metric="net_income"):
        self.metric = metric
        self.seen = []
    def validate(self, q, p):
        self.seen.append((q, p))
        if p.metric != self.metric:
            return None, "BGE disagreement"
        return {"metric": p.metric, "span": p.span, "similarity": .85, "margin": .09}, ""

def proposal(*pairs):
    return {"tasks": [{"operation": op, "span": span} for op, span in pairs]}

class GeneralRoutingTests(unittest.TestCase):
    def call(self, q, p, mapper=None, scope=None):
        mapper = mapper or FakeMapper()
        def generate(schema, prompt, payload):
            self.assertIs(schema, GeneralProposal)
            self.assertEqual(payload["question"], q)
            self.assertEqual(payload["resolved_scope"], scope or SCOPE)
            self.assertIn("financial_metric_catalog", payload)
            return p
        return route_general(q, SimpleNamespace(name="ollama"), mapper, generate, scope or SCOPE)

    def test_schema_one_classification_field_per_task(self):
        schema = GeneralProposal.model_json_schema()
        self.assertEqual(set(schema["properties"]), {"tasks"})
        self.assertEqual(set(schema["$defs"]["RequestedTask"]["properties"]), {"operation", "span"})

    def test_unknown_wording_calls_model_without_trigger(self):
        q = "What did the business have left over following every expense and tax?"
        m = FakeMapper()
        r = self.call(q, proposal(("net_income", q)), m)
        self.assertEqual(r.plan.intent, "numeric")
        self.assertEqual(r.plan.metrics, ["net_income"])
        self.assertEqual(len(m.seen), 1)
        self.assertEqual(r.mappings[0]["method"], "general_llm_bge_agreement")
        self.assertEqual(r.semantic_attempts[0]["schema_version"], "tasks_v2")
        self.assertFalse(r.focus)

    def test_clear_alias_is_verified_not_a_trigger(self):
        r = self.call("Revenue", proposal(("revenue", "Revenue")))
        self.assertEqual(r.plan.metrics, ["revenue"])
        self.assertEqual(r.mappings[0]["method"], "general_catalog_agreement")

    def test_numeric_comparison_derived_not_guessed(self):
        q = "Compare current assets with current liabilities"
        r = self.call(q, proposal(("current_assets", "current assets"),
                                  ("current_liabilities", "current liabilities")))
        self.assertEqual(r.plan.intent, "numeric")
        self.assertEqual(r.plan.metrics, ["current_assets", "current_liabilities"])
        self.assertFalse(r.focus)

    def test_model_metric_disagreement_stops(self):
        r = self.call("Revenue", proposal(("net_income", "Revenue")))
        self.assertEqual(r.plan.intent, "clarification_needed")
        self.assertEqual(r.plan.metrics, [])

    def test_model_semantic_disagreement_stops(self):
        q = "money still available following bills"
        r = self.call(q, proposal(("cash_and_equivalents", q)))
        self.assertEqual(r.plan.intent, "clarification_needed")

    def test_mixed_asks_two_separate_tasks(self):
        q = "Revenue and dependence on logistics partners"
        r = self.call(q, proposal(("revenue", "Revenue"), ("filing_evidence", "dependence on logistics partners")))
        self.assertEqual(r.plan.intent, "mixed")
        self.assertEqual(r.focus, "dependence on logistics partners")
        self.assertEqual(r.plan.metrics, ["revenue"])

    def test_open_ended_narrative(self):
        q = "Where does the firm see friction when entering new markets?"
        r = self.call(q, proposal(("filing_evidence", q)))
        self.assertEqual(r.plan.intent, "narrative")
        self.assertEqual(r.plan.metrics, [])

    def test_historical_risk_may_refer_to_future_harm(self):
        q = "What might happen if app providers restrict the business?"
        r = self.call(q, proposal(("filing_evidence", q)))
        self.assertEqual(r.plan.intent, "narrative")

    def test_risk_delta_exact_years(self):
        q = "Which constraints were described differently?"
        r = self.call(q, proposal(("disclosure_change", q)), scope={**SCOPE, "fiscal_years": [2022, 2024]})
        self.assertEqual(r.plan.intent, "risk_delta")
        self.assertEqual(self.call(q, proposal(("disclosure_change", q))).plan.intent, "clarification_needed")

    def test_ambiguous_request_model_stop(self):
        q = "Tell me the total loss"
        r = self.call(q, proposal(("ambiguous_metric", "total loss")))
        self.assertEqual(r.plan.intent, "clarification_needed")
        self.assertFalse(r.focus)
        self.assertFalse(r.plan.metrics)

    def test_outside_knowledge(self):
        q = "How do I bake bread?"
        r = self.call(q, proposal(("outside_domain", q)))
        self.assertEqual(r.plan.intent, "unsupported")

    def test_scope_veto(self):
        q = "OtherCompany revenue"
        r = self.call(q, proposal(("scope_problem", q)))
        self.assertEqual(r.plan.intent, "clarification_needed")

    def test_non_verbatim_or_partial_word_span(self):
        for q, p in [
            ("Tell me the figure", proposal(("revenue", "Revenue"))),
            ("What was disclosed?", proposal(("filing_evidence", "Made up topic"))),
            ("The amount was unrevenue", proposal(("revenue", "revenue"))),
        ]:
            with self.subTest(q=q):
                self.assertEqual(self.call(q, p).plan.intent, "clarification_needed")

    def test_invalid_plan_fail_closed(self):
        for p in (
            {"tasks": []}, {"tasks": [{"operation": "invented_metric", "span": "Revenue"}]},
            {"tasks": [{"operation": "revenue", "span": "Revenue", "amount": 123}]},
            {"tasks": [{"operation": "revenue", "span": ""}]},
            {"intent": "numeric", "tasks": [{"operation": "revenue", "span": "Revenue"}]},
        ):
            with self.subTest(p=p):
                r = self.call("Revenue", p)
                self.assertEqual(r.plan.intent, "clarification_needed")
                self.assertTrue(r.semantic_attempts[0]["validation_errors"])

    def test_overlapping_tasks_stop(self):
        q = "Revenue and dependence on suppliers"
        self.assertEqual(self.call(q, proposal(("revenue", "Revenue"), ("filing_evidence", q))).plan.intent, "clarification_needed")
        q = "net income and net income margin"
        self.assertEqual(self.call(q, proposal(("net_income", "net income"), ("net_margin_pct", "net income margin"))).plan.intent, "clarification_needed")

    def test_unsupported_task_vetoes_ready_task(self):
        q = "Revenue and an unavailable custom measure"
        r = self.call(q, proposal(("revenue", "Revenue"), ("unavailable_metric", "an unavailable custom measure")))
        self.assertEqual(r.plan.intent, "clarification_needed")
        self.assertFalse(r.plan.metrics)

    def test_unsupported_metric_not_silently_dropped(self):
        q = "Revenue and EBITDA"
        r = self.call(q, proposal(("revenue", "Revenue")))
        self.assertEqual(r.plan.intent, "clarification_needed")

    def test_unsupported_metric_can_be_document_topic(self):
        q = "Revenue and explain EBITDA disclosures"
        r = self.call(q, proposal(("revenue", "Revenue"), ("filing_evidence", "explain EBITDA disclosures")))
        self.assertEqual(r.plan.intent, "mixed")

    def test_executor_limits(self):
        q = "Revenue and how risk wording changed"
        r = self.call(q, proposal(("revenue", "Revenue"), ("disclosure_change", "how risk wording changed")),
                      scope={**SCOPE, "fiscal_years": [2022, 2024]})
        self.assertEqual(r.plan.intent, "clarification_needed")
        q = "Explain supplier reliance and regulation"
        r = self.call(q, proposal(("filing_evidence", "supplier reliance"), ("filing_evidence", "regulation")))
        self.assertEqual(r.plan.intent, "clarification_needed")

    def test_model_outage_no_search_fallback(self):
        def outage(*a): raise TimeoutError("model offline")
        r = route_general("Any unknown question", SimpleNamespace(name="ollama"), FakeMapper(), outage, SCOPE)
        self.assertEqual(r.plan.intent, "clarification_needed")
        self.assertFalse(r.plan.metrics)
        self.assertFalse(r.focus)

    def test_rules_backend_does_not_masquerade_as_general(self):
        r = route_general("Revenue", SimpleNamespace(name="rules"), FakeMapper(), None, SCOPE)
        self.assertEqual(r.plan.intent, "clarification_needed")

def test_general_engine_mock(snapshot):
    from finsight.agent import Engine
    from finsight.schemas import Query, QuoteSelection
    engine = Engine(snapshot, backend="rules", reranker="lexical", query_router="general")
    class Model:
        name = "mock_model"
        def generate_structured(self, system, payload, schema):
            if schema is GeneralProposal:
                q = payload["question"]
                if q == "Revenue":
                    return proposal(("revenue", "Revenue"))
                if q == "Total loss?":
                    return proposal(("ambiguous_metric", q))
                return proposal(("filing_evidence", q))
            assert schema is QuoteSelection
            return {"quotes": []}
    engine.model = Model()
    def ask(q): return engine.query(Query(question=q, tickers=["ALP"], fiscal_years=[2024]))
    r = ask("Revenue")
    assert r["status"] == "answered" and r["table"][0]["metric"] == "revenue"
    assert r["query_router"] == "general"
    r = ask("Total loss?")
    assert r["status"] == "clarification_needed" and not r["claims"] and not r["table"]
    assert not any(x["node"] == "execute" for x in r["trace"])
    r = ask("What supply chain risks are disclosed?")
    assert r["status"] == "insufficient_evidence" and not r["claims"]
    assert any(x["node"] == "compose" for x in r["trace"])

if __name__ == "__main__":
    unittest.main()
