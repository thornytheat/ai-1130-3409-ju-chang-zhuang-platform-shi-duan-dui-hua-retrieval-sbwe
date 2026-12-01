from .contracts import ProductionReply


def calculate(request: ProductionReply) -> dict:
    booking = request.booking
    evidence = request.evidence
    requested_minute = request.requested_minute
    followups = [key for key, value in booking.items() if value is None]
    followups.extend(
        row["topic"] + ":" + row["state"]
        for row in evidence
        if row["state"] != "allowed"
    )
    approve = bool(evidence) and not followups
    return {
        "decision": "confirm-loadin" if approve else "manual-coordination",
        "reason": "evidence-complete" if approve else "verification-needed",
        "handoff": {
            "desk": "stage-door" if approve else "production-office",
            "venue": booking["venue"],
            "minute": requested_minute,
            "followups": followups,
            "evidence": evidence,
        },
    }


def make_production_reply_receipt(request: ProductionReply, output: dict) -> dict:
    if not (
        (output["decision"] == "confirm-loadin")
        == (not output["handoff"]["followups"] and bool(request.evidence))
    ):
        raise ValueError("production_reply 结果无法与业务输入对账")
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
    }
