from copy import deepcopy

import pytest

from stage_clause.slot_evidence.contracts import StageInputError
from stage_clause.slot_evidence.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "rule_hits": [
        {
            "topic": "loadin",
            "sources": [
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
        }
    ],
    "required_topics": ["loadin"],
    "requested_minute": 1035,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_slot_evidence_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "evidence.0.state") == "allowed"
    assert value_at(data, "evidence.0.gate") == "East dock"
    assert value_at(data, "evidence.0.citations.0.id") == "G9"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_before_opening_cites_the_applicable_restriction(inputs):
    change = {"requested_minute": 1019}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "evidence.0.state") == "too-early"
    assert value_at(data, "evidence.0.citations.0.id") == "G9"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_exactly_at_opening_is_allowed(inputs):
    change = {"requested_minute": 1020}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "evidence.0.state") == "allowed"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_rule_creates_missing_cell(inputs):
    change = {"rule_hits": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "evidence.0.state") == "missing"
    assert value_at(data, "evidence.0.citations") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_rule_hits_is_a_contract_failure(inputs):
    inputs.pop("rule_hits")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "slot_evidence"
    assert invalid.value.fields == [{"field": "rule_hits", "kind": "missing"}]
    assert "rule_hits" in schema()["required"]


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
