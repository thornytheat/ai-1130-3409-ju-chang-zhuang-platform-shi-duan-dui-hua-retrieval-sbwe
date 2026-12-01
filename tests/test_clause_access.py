from copy import deepcopy

import pytest

from stage_clause.clause_access.contracts import StageInputError
from stage_clause.clause_access.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "booking": {
        "venue": "Grand",
        "production": "opera",
        "day": 10,
        "question": "loadin",
    },
    "clause_book": [
        {
            "id": "G9",
            "venue": "Grand",
            "revision": 2,
            "from_day": 8,
            "until_day": 20,
            "audience": "crew",
            "topic": "loadin",
            "text": "Crew loading uses East dock after 17:00.",
            "gate": "East dock",
            "start": 1020,
        },
        {
            "id": "G7",
            "venue": "Grand",
            "revision": 1,
            "from_day": 1,
            "until_day": 9,
            "audience": "crew",
            "topic": "loadin",
            "text": "Use West dock from 15:00.",
            "gate": "West dock",
            "start": 900,
        },
        {
            "id": "G8",
            "venue": "Grand",
            "revision": 3,
            "from_day": 8,
            "until_day": 20,
            "audience": "management",
            "topic": "loadin",
            "text": "Supervisor door from 14:00.",
            "gate": "Office",
            "start": 840,
        },
    ],
    "role": "crew",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_clause_access_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "visible_rules.0.id") == "G9"
    assert value_at(data, "filter_stats.permission") == 1
    assert value_at(data, "filter_stats.date") == 1
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_restricted_rule_cannot_reach_retrieval(inputs):
    change = {"role": "visitor"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "visible_rules") == []
    assert value_at(data, "filter_stats.permission") == 2
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_date_before_policy_activation_finds_historical_rule(inputs):
    change = {
        "booking": {
            "venue": "Grand",
            "production": "opera",
            "day": 5,
            "question": "loadin",
        }
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "visible_rules.0.id") == "G7"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_outside_venue_is_a_separate_reason(inputs):
    change = {
        "booking": {
            "venue": "Depot",
            "production": "opera",
            "day": 10,
            "question": "loadin",
        }
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "filter_stats.venue") == 3
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_booking_is_a_contract_failure(inputs):
    inputs.pop("booking")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "clause_access"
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
