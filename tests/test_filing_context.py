"""Source-reference wrappers are not topical relevance requirements."""
import unittest
from finsight.evidence import strip_source_context, topic_words, relevant, rank_candidates

class FilingContextTests(unittest.TestCase):
    def test_filing_reference_does_not_require_annual_word(self):
        q = "What regulatory risks does the company disclose in its FY2024 annual report?"
        passage = "New regulatory requirements could increase compliance costs."
        self.assertEqual(topic_words(q), ["regulat"])
        self.assertTrue(relevant(q, passage, "1a"))
        ranked = rank_candidates(q,[{"id":"x","ticker":"MOCK","fiscal_year":2024,
                                     "kind":"text","section":"1a","text":passage}])
        self.assertEqual(ranked[("MOCK",2024)][0]["quote"], passage)

    def test_multiple_filing_context_phrases(self):
        for q in (
            "What regulatory risks appear in its FY2024 annual report?",
            "What regulatory risks appear according to the 2024 Form 10-K?",
            "What regulatory risks appear from the annual filing?",
        ):
            self.assertEqual(strip_source_context(q), "What regulatory risks appear")

    def test_preserve_annual_when_it_is_a_topic(self):
        q = "What annual spending risks were disclosed?"
        self.assertEqual(strip_source_context(q),q)
        self.assertIn("annual",topic_words(q))
        # Do not remove a filing reference when it is itself the object of a question.
        q = "What risks affect the preparation of the annual report?"
        self.assertEqual(strip_source_context(q),q)

    def test_regulation_morphology_and_unrelated_rejection(self):
        q="What regulatory risks did the company disclose?"
        self.assertTrue(relevant(q,"New regulations could raise compliance costs.","1a"))
        self.assertFalse(relevant(q,"The company faces shipping delays.","1a"))

if __name__=="__main__":
    unittest.main()


def test_search_removes_filing_wrapper_without_changing_scope(engine,monkeypatch):
    from finsight.schemas import Query
    calls=[]
    search=engine.retriever.search
    def record(question,tickers,years,*args,**kwargs):
        calls.append((question,tickers,years))
        return search(question,tickers,years,*args,**kwargs)
    monkeypatch.setattr(engine.retriever,"search",record)
    q="What supply chain risks does Alpine disclose in its FY2024 annual report?"
    result=engine.query(Query(question=q,tickers=["ALP"],fiscal_years=[2024]))
    assert calls and calls[0]==("What supply chain risks does Alpine disclose",["ALP"],[2024])
    assert result["status"]=="answered"
    assert result["scope"]=={"tickers":["ALP"],"fiscal_years":[2024]}
    assert result["claims"] and all(c["ticker"]=="ALP" and c["fiscal_year"]==2024 for c in result["claims"])
