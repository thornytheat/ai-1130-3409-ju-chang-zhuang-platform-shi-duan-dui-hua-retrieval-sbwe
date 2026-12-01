from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
    previous, proposed = before["handoff"], after["handoff"]
    accepted = after["decision"] == "confirm-loadin"
    changed = (previous["venue"], previous["minute"]) != (
        proposed["venue"],
        proposed["minute"],
    )
    revoke = before["decision"] == "confirm-loadin" and (not accepted or changed)
    sources = [
        cite["id"]
        for row in proposed["evidence"]
        if row["state"] == "allowed"
        for cite in row["citations"]
    ]
    return {
        "void_old_call_time": previous["minute"] if revoke else None,
        "confirm_new_call_time": proposed["minute"] if accepted else None,
        "send_to": proposed["desk"],
        "recorded_rule_ids": list(dict.fromkeys(sources)),
        "questions_for_producer": proposed["followups"],
    }
