"""Evidence-selection regression tests using fictional source excerpts.

No SEC benchmark case IDs, reference answers, or special issuer rules are
used by the selector. The same logic applies to any retrieved company/year.
"""
import pytest

from finsight.evidence import (
    fallback_quotes,
    merge_model_quotes,
    rank_candidates,
    relevant,
    topic_words,
)


def chunk(identifier, text, year=2024, ticker="MOCK", score=0.5):
    return {
        "id": identifier,
        "kind": "text",
        "ticker": ticker,
        "fiscal_year": year,
        "section": "1a",
        "text": text,
        "score": score,
    }


@pytest.mark.parametrize("relationship", ["dependence", "dependency", "dependent"])
def test_dependency_word_forms_prioritize_direct_relationship(relationship):
    question = f"Explain {relationship} on external payment networks and merchant operations."
    direct = chunk("direct", "Merchant operations depend on external payment networks.", score=0.1)
    general = chunk(
        "general", "External payment networks may affect merchant operations.", score=0.9
    )
    chosen = fallback_quotes(rank_candidates(question, [general, direct]), 1)
    assert chosen == [{"id": "direct", "quote": direct["text"]}]


@pytest.mark.parametrize("query_word", ["predict", "predicting", "prediction", "forecasting"])
def test_activity_word_forms_prefer_action_over_generic_context(query_word):
    question = f"What risks arise from handling outsourced freight and {query_word} volumes?"
    direct = chunk(
        "direct", "Failure to handle freight or accurately forecast volumes increases costs.",
        score=0.1,
    )
    general = chunk(
        "general", "Outsourced freight volumes vary by region and season.", score=0.9
    )
    chosen = fallback_quotes(rank_candidates(question, [general, direct]), 1)
    assert chosen == [{"id": "direct", "quote": direct["text"]}]


def test_relationships_break_tie_between_equally_covered_sentences():
    question = "What risks arise from handling external freight and predicting volumes?"
    direct = chunk(
        "direct", "Failure to handle freight or forecast volumes increases costs.", score=0.1
    )
    general = chunk(
        "general", "External freight volumes and demand predictions vary by region.", score=0.9
    )
    chosen = fallback_quotes(rank_candidates(question, [general, direct]), 1)
    assert chosen[0]["id"] == "direct"


@pytest.mark.parametrize("actor_action", [
    "Hackers undertake attacks",
    "Hackers attacked",
    "A hacker is attacking",
])
def test_cyber_queries_accept_explicit_hacker_attack_context(actor_action):
    question = "What organized cybersecurity threats are disclosed?"
    passage = f"{actor_action} and organized threats can disrupt services."
    assert relevant(question, passage, "1a")
    chosen = fallback_quotes(rank_candidates(question, [chunk("a", passage)]), 1)
    assert chosen == [{"id": "a", "quote": passage}]


@pytest.mark.parametrize("passage", [
    "Organized attacks and threats against physical facilities may cause damage.",
    "Organized groups and threats can drive competition for personnel.",
    "Organized hackers provide training, but commercial threats remain.",
])
def test_generic_or_nonattack_context_does_not_pass_cyber_guard(passage):
    assert not relevant("What organized cybersecurity threats are disclosed?", passage, "1a")


def test_risk_delta_preserves_requested_activity_in_each_year():
    question = "How did risks from handling external freight and predicting volumes change?"
    previous = chunk("old", "Failure to handle freight or forecast volumes increases costs.", 2022)
    generic = chunk("generic", "External freight volumes and demand predictions vary by region.", 2022, score=1)
    latest = chunk("new", "We now predict volumes before handling freight shipments.", 2024)
    foreign = chunk("other", "We forecast volumes and handle freight.", 2024, ticker="OTHER")
    docs = [generic, previous, latest, foreign]
    ranked = rank_candidates(question, docs)
    assert fallback_quotes(ranked, 1) == [
        {"id": "old", "quote": previous["text"]},
        {"id": "new", "quote": latest["text"]},
        {"id": "other", "quote": foreign["text"]},
    ]
    proposed = [
        {"id": "generic", "quote": generic["text"]},
        {"id": "new", "quote": latest["text"]},
    ]
    merged = merge_model_quotes(question, ranked, {c["id"]: c for c in docs}, proposed, True)
    assert merged[0]["id"] == "old"
    assert all(q["quote"] in {c["id"]: c for c in docs}[q["id"]]["text"] for q in merged)


def test_selection_equivalences_do_not_change_retrieval_tokens():
    # The existing retrieval path still receives the original lexical vocabulary.
    assert topic_words("dependence forecasting") == ["dependenc", "forecast"]
    assert topic_words("depend predicting") == ["depend", "predict"]
