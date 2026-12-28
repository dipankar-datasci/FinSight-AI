"""Regression tests for versioned evaluation and citation/source reliability."""
from copy import deepcopy

import pytest

from finsight.evaluation import (
    aggregate, case, fixture_cases, score_case, source_fact_lookup, validate_cases,
)
from finsight.facts import fact_evidence
from finsight.schemas import Query


@pytest.fixture(scope="module")
def examples(engine):
    chunks = {c["chunk_id"]: c for c in engine.retriever.chunks}
    facts = source_fact_lookup(engine.path)
    cases = fixture_cases("test")
    def get(family):
        c = next(c for c in cases if c["family"] == family)
        r = engine.query(Query(question=c["question"], tickers=c["tickers"],
                               fiscal_years=c["fiscal_years"]))
        assert score_case(c, r, chunks, facts)["success"]
        return c, r
    return get("numeric"), get("narrative"), get("abstention"), chunks, facts


def example(examples, i):
    return (*deepcopy(examples[i]), examples[3], examples[4])


@pytest.mark.parametrize("mutation", ["extra_row", "duplicate_row", "missing_row", "wrong_unit", "nan_value"])
def test_bad_numeric_output_fails(examples, mutation):
    c, r, chunks, facts = example(examples, 0)
    if mutation == "extra_row":
        other = next(f for f in facts.values() if f["metric"]=="revenue" and f["ticker"] != r["table"][0]["ticker"])
        r["table"].append({**other,"status":"ok","evidence_ids":[other["fact_id"]]})
        r["citations"].append(fact_evidence(other))
    elif mutation == "duplicate_row":
        r["table"].append(deepcopy(r["table"][0]))
    elif mutation == "missing_row":
        r["table"] = []
        r["citations"] = []
    elif mutation == "wrong_unit":
        r["table"][0]["unit"] = "percent"
    else:
        r["table"][0]["value"] = "NaN"
    score = score_case(c, r, chunks, facts)
    assert not score["success"]
    if mutation == "extra_row":
        assert score["numeric_hits"] == 1
        assert score["numeric_predictions"] == 2
        assert score["unexpected_numeric_rows"] == 1
        assert aggregate([{"score":score}])["numeric_precision"] == 0.5
    if mutation == "duplicate_row":
        assert score["duplicate_numeric_rows"] == 1
        assert score["numeric_hits"] == 0


@pytest.mark.parametrize("mutation", ["no_refs", "fake_id", "wrong_year", "wrong_text", "duplicate_citation", "wrong_metric"])
def test_numeric_lineage_failures(examples, mutation):
    c, r, chunks, facts = example(examples, 0)
    if mutation == "no_refs":
        r["table"][0]["evidence_ids"] = []
        r["citations"] = []
    elif mutation == "fake_id":
        r["citations"][0]["id"] = "invented"
        r["table"][0]["evidence_ids"] = ["invented"]
    elif mutation == "wrong_year":
        r["citations"][0]["fiscal_year"] = 2022
    elif mutation == "wrong_text":
        r["citations"][0]["text"] = "invented amount"
    elif mutation == "duplicate_citation":
        r["citations"].append(deepcopy(r["citations"][0]))
    else:
        row = r["table"][0]
        other = next(f for f in facts.values() if f["ticker"]==row["ticker"] and f["fiscal_year"]==row["fiscal_year"] and f["metric"]!=row["metric"])
        r["citations"] = [fact_evidence(other)]
        row["evidence_ids"] = [other["fact_id"]]
    score = score_case(c, r, chunks, facts)
    assert not score["success"]
    if mutation == "no_refs":
        assert score["grounding_items_total"] == 1
        assert score["grounded_items"] == 0
    if mutation == "fake_id":
        assert score["citation_ids_valid"] == score["citation_ids_total"]
        assert score["citation_sources_valid"] == 0


@pytest.mark.parametrize("mutation", ["no_refs", "wrong_source", "fabricated_quote", "outside_scope"])
def test_narrative_grounding_failures(examples, mutation):
    c, r, chunks, facts = example(examples, 1)
    if mutation == "no_refs":
        r["claims"][0]["evidence_ids"] = []
    elif mutation == "wrong_source":
        r["citations"][0]["doc_id"] = "other-document"
    elif mutation == "fabricated_quote":
        r["claims"][0]["text"] += " A fabricated continuation."
    else:
        r["claims"].append({**r["claims"][0], "ticker":"OTHER"})
    assert not score_case(c, r, chunks, facts)["success"]


def test_abstention_with_answer_payload_fails(examples):
    c, r, chunks, facts = example(examples, 2)
    r["table"] = deepcopy(examples[0][1]["table"])
    r["citations"] = deepcopy(examples[0][1]["citations"])
    score = score_case(c, r, chunks, facts)
    assert score["status_correct"]
    assert not score["success"]


@pytest.mark.parametrize("mutation", ["empty", "duplicate_case", "draft", "empty_answer", "duplicate_gold", "nonfinite", "negative_tol", "abstention_with_gold", "empty_passage"])
def test_invalid_benchmark_labels_rejected(mutation):
    rows = deepcopy(fixture_cases("test"))
    if mutation == "empty":
        rows = []
    elif mutation == "duplicate_case":
        rows.append(deepcopy(rows[0]))
    elif mutation == "draft":
        rows[0]["reviewed"] = False
    elif mutation == "empty_answer":
        rows[0]["gold_numeric"] = []
    elif mutation == "duplicate_gold":
        rows[0]["gold_numeric"].append(deepcopy(rows[0]["gold_numeric"][0]))
    elif mutation == "nonfinite":
        rows[0]["gold_numeric"][0]["value"] = "Infinity"
    elif mutation == "negative_tol":
        rows[0]["gold_numeric"][0]["tolerance"] = "-1"
    elif mutation == "abstention_with_gold":
        rows[0]["expected_status"] = "unsupported"
    else:
        next(c for c in rows if c["gold_passages"])["gold_passages"][0]["contains"] = ""
    with pytest.raises(ValueError):
        validate_cases(rows)


def test_valid_fixture_and_draft_opt_in():
    rows = fixture_cases("test")
    validate_cases(rows)
    rows[0]["reviewed"] = False
    validate_cases(rows, allow_draft=True)


def test_numeric_scope_can_pass_with_legitimate_previous_year_inputs(engine):
    c = next(c for c in fixture_cases("test") if c["gold_numeric"]
             and c["gold_numeric"][0]["metric"] == "revenue_growth_pct")
    r = engine.query(Query(question=c["question"], tickers=c["tickers"], fiscal_years=c["fiscal_years"]))
    score = score_case(c, r, {x["chunk_id"]:x for x in engine.retriever.chunks}, source_fact_lookup(engine.path))
    assert score["success"]
    assert score["grounded_items"] == 1
