from copy import deepcopy

import pytest

from stage_clause.production_reply.contracts import StageInputError
from stage_clause.production_reply.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "booking": {
        "venue": "Grand",
        "production": "opera",
        "day": 10,
        "question": "loadin",
    },
    "evidence": [
        {
            "topic": "loadin",
            "state": "allowed",
            "gate": "East dock",
            "citations": [
                {"id": "G9", "quote": "Crew loading uses East dock after 17:00."}
            ],
        }
    ],
    "requested_minute": 1035,
    "fleet_deadline_minute": None,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_production_reply_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "confirm-loadin"
    assert value_at(data, "handoff.desk") == "stage-door"
    assert value_at(data, "handoff.evidence.0.citations.0.id") == "G9"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_missing_production_blocks_apparently_valid_rule(inputs):
    change = {
        "booking": {
            "venue": "Grand",
            "production": None,
            "day": 10,
            "question": "loadin",
        }
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "manual-coordination"
    assert value_at(data, "handoff.followups") == ["production"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_evidence_cannot_confirm_booking(inputs):
    change = {"evidence": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "manual-coordination"
    assert value_at(data, "handoff.desk") == "production-office"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_contested_rule_routes_to_production(inputs):
    change = {
        "evidence": [
            {"topic": "loadin", "state": "conflict", "gate": None, "citations": []}
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "manual-coordination"
    assert value_at(data, "handoff.followups") == ["loadin:conflict"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_booking_is_a_contract_failure(inputs):
    inputs.pop("booking")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "production_reply"
    assert invalid.value.fields == [{"field": "booking", "kind": "missing"}]
    assert "booking" in schema()["required"]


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
