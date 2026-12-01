from copy import deepcopy

import pytest

from stage_clause.loading_retrieval.contracts import StageInputError
from stage_clause.loading_retrieval.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "visible_rules": [
        {
            "audience": "crew",
            "from_day": 8,
            "gate": "East dock",
            "id": "G9",
            "revision": 2,
            "start": 1020,
            "text": "Crew loading uses East dock after 17:00.",
            "topic": "loadin",
            "until_day": 20,
            "venue": "Grand",
        }
    ],
    "booking": {
        "venue": "Grand",
        "production": "opera",
        "day": 10,
        "question": "loadin",
    },
    "required_topics": ["loadin"],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_loading_retrieval_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "retrieved_topics") == ["loadin"]
    assert value_at(data, "rule_hits.0.sources.0.id") == "G9"
    assert value_at(data, "asked") == "loadin"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_unrelated_topic_has_no_citable_document(inputs):
    change = {"required_topics": ["parking"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "rule_hits") == []
    assert value_at(data, "retrieved_topics") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_case_fold_retains_topic_name_used_by_customer(inputs):
    change = {"required_topics": ["LOADIN"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "retrieved_topics") == ["LOADIN"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_prompt_still_yields_structured_sources(inputs):
    change = {
        "booking": {
            "venue": "Grand",
            "production": "opera",
            "day": 10,
            "question": None,
        }
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "asked") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_visible_rules_is_a_contract_failure(inputs):
    inputs.pop("visible_rules")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "loading_retrieval"
    assert invalid.value.fields == [{"field": "visible_rules", "kind": "missing"}]
    assert "visible_rules" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
