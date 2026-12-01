from .contracts import TurnBindings


def calculate(request: TurnBindings) -> dict:
    turns = request.turns
    state = {}
    initial = {"venue": None, "production": None, "day": None, "question": None}
    for row in turns:
        if row.get("venue") and row["venue"] != state.get("venue"):
            state.clear()
        for key in initial:
            if key in row:
                state[key] = row[key]
    resolved = initial | state
    inherited = sorted(
        k
        for k in ("venue", "day", "production")
        if turns and k not in turns[-1] and resolved[k] is not None
    )
    return {"booking": resolved, "turn_count": len(turns), "inherited": inherited}


def make_turn_bindings_receipt(request: TurnBindings, output: dict) -> dict:
    if not (output["turn_count"] == len(request.turns)):
        raise ValueError("turn_bindings 结果无法与业务输入对账")
    return {
        "inherited": output["inherited"],
        "remembered_venue": output["booking"]["venue"],
        "retained_production": output["booking"]["production"],
        "inferred_service_date": output["booking"]["day"],
        "meaningful_turns": sum(bool(r) for r in request.turns),
        "transfers_between_venues": sum(
            bool(row.get("venue")) for row in request.turns
        ),
        "final_question_topic": output["booking"]["question"],
    }
