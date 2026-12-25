"""Regression tests for general topic ranking and complete-list evidence.

Synthetic examples only; no benchmark labels are embedded in implementation.
"""
import unittest
from finsight.evidence import (complete_sentences, focused_lexical_scores, relevant,
                               rank_candidates, merge_model_quotes)
from finsight.retrieval import Retriever
import numpy as np


def evidence(i, text, y=2024):
    return dict(id=i, kind="text", ticker="MOCK", fiscal_year=y, section="1a", text=text, score=0)


class FocusedEvidenceTests(unittest.TestCase):
    def test_complete_bullet_preserved_and_ragged_tail_dropped(self):
        text = "fragment from prior chunk; • disruptions at external suppliers can interrupt shipments; • incomplete ending without punctuation"
        extracted = complete_sentences(text)
        self.assertEqual(extracted, ["• disruptions at external suppliers can interrupt shipments;"])
        self.assertTrue(all(s in text for s in extracted))

    def test_next_bullet_marks_end_without_punctuation(self):
        text = "• additional costs from component shortages • an unfinished final item"
        self.assertEqual(complete_sentences(text), ["• additional costs from component shortages"])

    def test_cyber_query_does_not_accept_competition_passage(self):
        q = "What cybersecurity risks arise from third-party libraries?"
        self.assertFalse(relevant(q, "Third party libraries compete for developers.", "1a"))
        self.assertTrue(relevant(q, "Vulnerabilities in third party libraries can expose systems to cyberattacks.", "1a"))

    def test_normalized_lexical_ranking(self):
        q = "What cybersecurity risks arise from third-party libraries?"
        docs = ["Third party libraries compete for market share.",
                "Vulnerabilities in third party libraries may enable cyberattacks.",
                "Unrelated financial reporting matter."]
        scores = focused_lexical_scores(q, docs)
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[0], scores[2])

    def test_scope_boilerplate_excluded(self):
        self.assertIsNone(focused_lexical_scores("What risks did DEMO disclose in FY2024?",
                                                 ["A regulatory matter."], ["DEMO"]))
        self.assertGreater(focused_lexical_scores("What supplier risks did DEMO disclose in FY2024?",
                         ["The supplier may default.", "DEMO fiscal year reporting."], ["DEMO"])[0],0)

    def test_limitations_rank_before_description(self):
        docs = [evidence("method", "The company uses insurance policies for equipment losses."),
                evidence("constraint", "Insurance policies may not cover all equipment losses.")]
        ranked = rank_candidates("Explain limitations of insurance policies for equipment losses.", docs)
        self.assertEqual(ranked[("MOCK",2024)][0]["id"], "constraint")

    def test_bullets_rank_as_evidence(self):
        docs = [evidence("list", "previous list item; • exposure to foreign supplier disruption could delay production; • truncated end")]
        ranked = rank_candidates("What foreign supplier risks could disrupt production?", docs)
        self.assertIn("foreign supplier disruption", ranked[("MOCK",2024)][0]["quote"])

    def test_one_strong_ranked_candidate_reserved(self):
        docs = [evidence("a","Supplier shortages can delay production and increase costs."),
                evidence("b","Supplier shortages can delay production."),
                evidence("c","Supplier shortages may shift production.")]
        q = "What supplier shortages delay production and increase costs?"
        ranked = rank_candidates(q,docs)
        model = [{"id":"b","quote":docs[1]["text"]},{"id":"c","quote":docs[2]["text"]}]
        chosen = merge_model_quotes(q,ranked,{d["id"]:d for d in docs},model)
        self.assertEqual(chosen[0]["id"],"a")
        self.assertEqual(chosen[1]["id"],"b")

    def test_delta_reserves_stronger_topic_coverage(self):
        docs = [evidence("a","Component shortages and shipping delays increase production costs.",2022),
                evidence("b","Component shortages and shipping delays occur.",2022),
                evidence("c","Component shortages and shipping delays increase production costs.",2024)]
        q = "How did component shortages and shipping delays affect production costs?"
        ranked=rank_candidates(q,docs)
        model=[{"id":"b","quote":docs[1]["text"]},{"id":"c","quote":docs[2]["text"]}]
        ids=[v["id"] for v in merge_model_quotes(q,ranked,{d["id"]:d for d in docs},model,True)]
        self.assertEqual(ids[0],"a")
        self.assertIn("c",ids)

    def test_agentic_candidate_union_and_scope(self):
        r = Retriever.__new__(Retriever)
        texts = ["Third party libraries compete for developers.",
                 "Vulnerabilities in third party libraries enable cyberattacks.",
                 "Third party libraries have cyberattack vulnerabilities.",
                 "Unrelated accounting risks."]
        r.chunks = [dict(chunk_id=str(i), modality="text", ticker="OTHER" if i==2 else "MOCK",
                         company="Other Corp" if i==2 else "Mock Inc", fiscal_year=2024, doc_id=str(i),
                         source_url="https://example.invalid", section="1a", section_title="Risk Factors",
                         locator=str(i), text=t, search_text=t) for i,t in enumerate(texts)]
        r.vectors = np.zeros((len(texts),4),dtype=np.float32)
        class Dummy:
            def encode(self,*a,**kw): return np.zeros((1,4),dtype=np.float32)
        r.embed = Dummy()
        r.reranker="lexical"
        hits=r.search("What cybersecurity risks arise from third-party libraries?",["MOCK"],[2024],mode="agentic",section="1a",k=2)
        self.assertEqual(hits[0]["id"],"1")
        self.assertTrue(all(h["ticker"]=="MOCK" for h in hits))


if __name__=="__main__":
    unittest.main()
