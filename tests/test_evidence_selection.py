"""Offline tests for the candidate selector (no Ollama, GPU or SEC access)."""
import unittest

from finsight.evidence import (
    complete_sentences, rank_candidates, fallback_quotes, candidate_payload, relevant
)


def chunk(id, text, year=2024, ticker="DEMO", score=0.5, section="1a"):
    return {"id": id, "text": text, "ticker": ticker, "fiscal_year": year,
            "kind": "text", "section": section, "score": score}


class EvidenceSelectionTests(unittest.TestCase):
    def test_late_sentence_in_lower_ranked_chunk_is_not_discarded(self):
        docs = [
            chunk("high", "The company faces intense competition in its market. "
                          "Competition for engineers may increase staffing expenses.", score=0.95),
            chunk("low", "A general historical statement. " * 60 +
                  "Discount pricing reduces margins during intense price competition.", score=0.2),
        ]
        candidates = rank_candidates("What pricing competition risk affects margins?", docs)
        chosen = fallback_quotes(candidates, 1)
        self.assertEqual(chosen[0]["id"], "low")
        self.assertIn("Discount pricing reduces margins", chosen[0]["quote"])
        prompt = candidate_payload(candidates, {d["id"]: d for d in docs})
        self.assertTrue(any(p["id"] == "low" for p in prompt))
        self.assertTrue(all(p["text"] in {d["id"]: d["text"] for d in docs}[p["id"]] for p in prompt))

    def test_ragged_edges_are_not_returned(self):
        self.assertEqual(complete_sentences("incomplete beginning. A complete report sentence. An incomplete tail"),
                         ["A complete report sentence."])

    def test_query_scaffolding_cannot_drive_relevance(self):
        q = "What caused a change in the orbital period of planet Neptune?"
        self.assertFalse(relevant(q, "A ground station service uses orbital communications.", "1"))
        self.assertFalse(rank_candidates(q,[chunk("x","A ground station service uses orbital communications.")]))

    def test_round_robin_covers_multiple_years(self):
        docs = [chunk(str(y), "The company relies on specialized suppliers. "
                             "A supplier shortage could delay shipments.",y)
                for y in (2022, 2023, 2024)]
        ranked=rank_candidates("What supplier shortage risks are disclosed?",docs)
        excerpts=candidate_payload(ranked,{d["id"]:d for d in docs},budget=600)
        self.assertEqual({e["fiscal_year"] for e in excerpts},{2022,2023,2024})
        self.assertEqual(len(fallback_quotes(ranked,1)),3)

    def test_overlap_deduplicated(self):
        a="A supplier shortage could delay shipments."
        ranked=rank_candidates("supplier shortage", [chunk("a",a),chunk("b",a)])
        self.assertEqual(len(fallback_quotes(ranked)),1)

    def test_scope_and_numeric_year_are_ignored(self):
        self.assertTrue(relevant("How did DEMO's FY2024 supplier shortage risks change?",
                                 "A supplier shortage could delay shipments.", "1a", ["DEMO"]))

    def test_general_risk_query_requires_risk_section(self):
        self.assertTrue(relevant("What risks were disclosed?", "Production may be interrupted.", "1a"))
        self.assertFalse(relevant("What risks were disclosed?", "Production may be interrupted.", "7"))

    def test_no_fact_rows_used_for_document_candidates(self):
        d=chunk("fact","A supplier shortage could delay shipments.")
        d["kind"]="fact"
        self.assertEqual(rank_candidates("supplier shortage",[d]),{})


if __name__=="__main__":
    unittest.main()
