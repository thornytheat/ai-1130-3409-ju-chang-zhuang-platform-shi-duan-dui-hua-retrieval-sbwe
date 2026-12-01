from copy import deepcopy

import pytest

from stage_clause.turn_bindings.contracts import StageInputError
from stage_clause.turn_bindings.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "turns": [
        {"venue": "Grand", "production": "opera", "day": 10, "question": "dock"},
        {"question": "loadin"},
    ]
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_turn_bindings_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "booking.venue") == "Grand"
    assert value_at(data, "booking.question") == "loadin"
    assert value_at(data, "inherited") == ["day", "production", "venue"]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_new_venue_invalidates_old_production_context(inputs):
    change = {
        "turns": [
            {"venue": "Grand", "production": "opera", "day": 10},
            {"venue": "Depot", "question": "loadin"},
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "booking.venue") == "Depot"
    assert value_at(data, "booking.production") == None
    assert value_at(data, "booking.day") == None
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_turn_history_requests_details(inputs):
    change = {"turns": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "booking.question") == None
    assert value_at(data, "turn_count") == 0
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_day_revision_overrides_previous_mention(inputs):
    change = {
        "turns": [{"venue": "Grand", "day": 10}, {"day": 12, "question": "loadin"}]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "booking.day") == 12
    assert value_at(data, "inherited") == ["venue"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_turns_is_a_contract_failure(inputs):
    inputs.pop("turns")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "turn_bindings"
    assert invalid.value.fields == [{"field": "turns", "kind": "missing"}]
    assert "turns" in schema()["required"]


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
