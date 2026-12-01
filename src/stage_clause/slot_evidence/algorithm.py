from .contracts import SlotEvidence


def calculate(request: SlotEvidence) -> dict:
    rule_hits = request.rule_hits
    required_topics = request.required_topics
    requested_minute = request.requested_minute
    retrieved = {row["topic"]: row["sources"] for row in rule_hits}
    evidence = []
    for topic in required_topics:
        docs = retrieved.get(topic, [])
        positions = {(d["gate"], d["start"]) for d in docs}
        first = next(iter(positions)) if len(positions) == 1 else None
        state = (
            "missing"
            if not docs
            else "conflict"
            if not first
            else "allowed"
            if requested_minute >= first[1]
            else "too-early"
        )
        evidence.append(
            {
                "topic": topic,
                "state": state,
                "gate": first[0] if first else None,
                "start": first[1] if first else None,
                "citations": [{"id": d["id"], "quote": d["text"]} for d in docs],
            }
        )
    return {"evidence": evidence}


def make_slot_evidence_receipt(request: SlotEvidence, output: dict) -> dict:
    if not (len(output["evidence"]) == len(request.required_topics)):
        raise ValueError("slot_evidence 结果无法与业务输入对账")
    return {
        "witnessed": sum(row["state"] == "allowed" for row in output["evidence"]),
        "gates_witnessed": [r["gate"] for r in output["evidence"] if r["gate"]],
        "unsupported_requirements": [
            r["topic"] for r in output["evidence"] if r["state"] == "missing"
        ],
        "blocked_by_open_time": [
            r["topic"] for r in output["evidence"] if r["state"] == "too-early"
        ],
        "disputed_access_topics": [
            r["topic"] for r in output["evidence"] if r["state"] == "conflict"
        ],
        "proposed_arrival_minute": request.requested_minute,
        "confirmed_refs": [c["id"] for r in output["evidence"] for c in r["citations"]],
    }
