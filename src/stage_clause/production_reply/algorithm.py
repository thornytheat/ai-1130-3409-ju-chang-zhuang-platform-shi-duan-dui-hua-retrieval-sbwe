from .contracts import ProductionReply

DISPATCHABLE = "confirm-loadin", "reschedule-loadin"
TIMING_ONLY = {"allowed", "too-early"}


def common_window(evidence):
    """门位唯一且每项证据都有开放分钟时，给出对每种解释都有效的共用窗口。"""
    gates = {row["gate"] for row in evidence}
    starts = [row.get("start") for row in evidence]
    if len(gates) != 1 or any(start is None for start in starts):
        return None
    gate = next(iter(gates))
    if gate is None:
        return None
    return {"gate": gate, "start": max(starts)}


def calculate(request: ProductionReply) -> dict:
    booking = request.booking
    evidence = request.evidence
    requested_minute = request.requested_minute
    deadline = request.fleet_deadline_minute
    followups = [key for key, value in booking.items() if value is None]
    followups.extend(
        row["topic"] + ":" + row["state"]
        for row in evidence
        if row["state"] != "allowed"
    )
    approve = bool(evidence) and not followups
    blocked = [key for key, value in booking.items() if value is None]
    blocked.extend(
        row["topic"] + ":" + row["state"]
        for row in evidence
        if row["state"] not in TIMING_ONLY
    )
    window = common_window(evidence)
    rescheduled = (
        not approve
        and not blocked
        and window is not None
        and deadline is not None
        and requested_minute < window["start"] <= deadline
    )
    if approve:
        decision, reason = "confirm-loadin", "evidence-complete"
    elif rescheduled:
        decision, reason = "reschedule-loadin", "common-window-rebooked"
    else:
        decision, reason = "manual-coordination", "verification-needed"
    dispatchable = decision in DISPATCHABLE
    return {
        "decision": decision,
        "reason": reason,
        "handoff": {
            "desk": "stage-door" if dispatchable else "production-office",
            "venue": booking["venue"],
            "minute": window["start"] if rescheduled else requested_minute,
            "followups": [] if rescheduled else followups,
            "evidence": evidence,
        },
    }


def make_production_reply_receipt(request: ProductionReply, output: dict) -> dict:
    dispatchable = output["decision"] in DISPATCHABLE
    if not (
        dispatchable
        == (not output["handoff"]["followups"] and bool(request.evidence))
    ):
        raise ValueError("production_reply 结果无法与业务输入对账")
    window = common_window(request.evidence)
    rescheduled = output["decision"] == "reschedule-loadin"
    if rescheduled and not (
        window is not None
        and request.fleet_deadline_minute is not None
        and output["handoff"]["minute"] == window["start"]
        and window["start"] <= request.fleet_deadline_minute
    ):
        raise ValueError("改约时刻必须落在车队最晚进场时间之前")
    return {
        "citations": sum(len(row["citations"]) for row in request.evidence),
        "work_order_destination": output["handoff"]["desk"],
        "final_missing_items": output["handoff"]["followups"],
        "loadin_has_explanation": bool(output["handoff"]["evidence"]),
        "gate_changes_needed": [
            r["gate"] for r in request.evidence if r["state"] == "too-early"
        ],
        "cites_to_read": sorted(
            {c["id"] for r in request.evidence for c in r["citations"]}
        ),
        "venue_on_coordinator_slip": output["handoff"]["venue"],
        "fleet_deadline_minute": request.fleet_deadline_minute,
        "rescheduled_call_minute": output["handoff"]["minute"] if rescheduled else None,
    }
