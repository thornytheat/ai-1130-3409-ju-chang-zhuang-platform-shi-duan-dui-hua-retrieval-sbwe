from copy import deepcopy

import pytest

from stage_clause.comparison import compare
from stage_clause.documents import read_scenario
from stage_clause.production_reply.contracts import StageInputError
from stage_clause.production_reply.service import execute
from stage_clause.workflow import run
from conftest import value_at


@pytest.fixture
def rack_case():
    return deepcopy(read_scenario("rack"))


def test_rack_question_keeps_both_interpretations_as_separate_topics(rack_case):
    receipt = run(rack_case)
    evidence = value_at(receipt, "result.handoff.evidence")
    assert {row["topic"] for row in evidence} == {"audio-rack", "lighting-truss"}
    assert {row["citations"][0]["id"] for row in evidence} == {"L1", "L2"}
    assert value_at(receipt, "result.handoff.evidence.0.gate") == "East dock"


def test_no_common_window_at_requested_time_rebooks_to_latest_opening(rack_case):
    result = run(rack_case, summary=True)["result"]
    assert result["decision"] == "reschedule-loadin"
    assert result["reason"] == "common-window-rebooked"
    handoff = result["handoff"]
    assert handoff["desk"] == "stage-door"
    # 17:30 对灯光架（17:00 起）和音响架（17:30 起）两种解释都有效
    assert handoff["minute"] == 1050
    assert handoff["followups"] == []
    states = {row["topic"]: row["state"] for row in handoff["evidence"]}
    assert states == {"audio-rack": "too-early", "lighting-truss": "allowed"}


def test_changing_only_fleet_deadline_flips_rebooking_to_manual_handoff(rack_case):
    amendment = deepcopy(rack_case)
    amendment["fleet_deadline_minute"] = 1049
    result = run(amendment, summary=True)["result"]
    assert result["decision"] == "manual-coordination"
    assert result["handoff"]["desk"] == "production-office"
    assert result["handoff"]["minute"] == 1035
    assert result["handoff"]["followups"] == ["audio-rack:too-early"]
    report = compare(rack_case, amendment)
    assert report["decisions_differ"] is True
    assert [change["stage"] for change in report["changes"]] == ["production_reply"]


@pytest.mark.parametrize("deadline", [1050, 1060, 1080])
def test_deadline_at_or_after_common_window_still_dispatches(rack_case, deadline):
    amendment = deepcopy(rack_case)
    amendment["fleet_deadline_minute"] = deadline
    result = run(amendment, summary=True)["result"]
    assert result["decision"] == "reschedule-loadin"
    assert result["handoff"]["minute"] == 1050
    assert compare(rack_case, amendment)["decisions_differ"] is False


def test_deadline_exactly_one_minute_before_window_blocks_the_booking(rack_case):
    amendment = deepcopy(rack_case)
    amendment["fleet_deadline_minute"] = 1049
    assert run(amendment, summary=True)["result"]["decision"] == "manual-coordination"


def test_without_fleet_deadline_the_old_too_early_followup_is_kept(rack_case):
    amendment = deepcopy(rack_case)
    amendment["fleet_deadline_minute"] = None
    result = run(amendment, summary=True)["result"]
    assert result["decision"] == "manual-coordination"
    assert result["handoff"]["followups"] == ["audio-rack:too-early"]


def test_divergent_gates_cannot_be_sent_to_the_fleet(rack_case):
    amendment = deepcopy(rack_case)
    amendment["clause_book"][1]["gate"] = "West dock"
    result = run(amendment, summary=True)["result"]
    assert result["decision"] == "manual-coordination"
    assert result["handoff"]["desk"] == "production-office"


def test_missing_rule_for_one_rack_interpretation_routes_to_preparation(rack_case):
    amendment = deepcopy(rack_case)
    amendment["clause_book"] = [
        rule for rule in amendment["clause_book"] if rule["topic"] != "audio-rack"
    ]
    result = run(amendment, summary=True)["result"]
    assert result["decision"] == "manual-coordination"
    assert result["handoff"]["followups"] == ["audio-rack:missing"]


def test_permission_filter_still_excludes_management_clause_for_crew(rack_case):
    receipt = run(rack_case)
    access = next(
        stage for stage in receipt["stages"] if stage["stage"] == "clause_access"
    )
    assert access["data"]["filter_stats"]["permission"] == 1
    assert [rule["id"] for rule in access["data"]["visible_rules"]] == ["L1", "L2"]


def test_rack_receipt_verifies_against_its_source(rack_case):
    from stage_clause.receipt import verify

    receipt = run(rack_case)
    outcome = verify(receipt, rack_case)
    assert outcome["valid"] is True
    assert outcome["damaged_stages"] == []


def test_slot_evidence_carries_the_clause_opening_minute(rack_case):
    receipt = run(rack_case)
    evidence_stage = next(
        stage for stage in receipt["stages"] if stage["stage"] == "slot_evidence"
    )
    openings = {
        row["topic"]: row["start"] for row in evidence_stage["data"]["evidence"]
    }
    assert openings == {"audio-rack": 1050, "lighting-truss": 1020}


def test_fleet_deadline_is_a_required_contract_field(rack_case):
    document = {
        "booking": {"venue": "Grand", "production": "opera", "day": 10, "question": "架子"},
        "evidence": [
            {
                "topic": "audio-rack",
                "state": "too-early",
                "gate": "East dock",
                "start": 1050,
                "citations": [{"id": "L2", "quote": "x"}],
            }
        ],
        "requested_minute": 1035,
    }
    with pytest.raises(StageInputError) as invalid:
        execute(document)
    assert invalid.value.stage == "production_reply"
    assert invalid.value.fields[0]["field"] == "fleet_deadline_minute"


@pytest.mark.parametrize("bad_deadline", [-1, 1440])
def test_fleet_deadline_must_stay_inside_the_business_day(rack_case, bad_deadline):
    document = {
        "booking": {"venue": "Grand", "production": "opera", "day": 10, "question": "架子"},
        "evidence": [
            {
                "topic": "audio-rack",
                "state": "too-early",
                "gate": "East dock",
                "start": 1050,
                "citations": [{"id": "L2", "quote": "x"}],
            }
        ],
        "requested_minute": 1035,
        "fleet_deadline_minute": bad_deadline,
    }
    with pytest.raises(StageInputError):
        execute(document)


def test_single_topic_too_early_can_also_rebook_within_fleet_deadline():
    document = {
        "booking": {"venue": "Grand", "production": "opera", "day": 10, "question": "loadin"},
        "evidence": [
            {
                "topic": "loadin",
                "state": "too-early",
                "gate": "East dock",
                "start": 1020,
                "citations": [{"id": "G9", "quote": "x"}],
            }
        ],
        "requested_minute": 1000,
        "fleet_deadline_minute": 1080,
    }
    result = execute(document)
    assert result["decision"] == "reschedule-loadin"
    assert result["handoff"]["minute"] == 1020
    assert result["handoff"]["followups"] == []


def test_rack_scenario_is_served_over_http(client):
    response = client.get("/api/scenarios/rack")
    assert response.status_code == 200
    values = response.json()["values"]
    decision = client.post("/api/run", json=values).json()["result"]["decision"]
    assert decision == "reschedule-loadin"
