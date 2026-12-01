from .contracts import ClauseAccess
from collections import Counter


def calculate(request: ClauseAccess) -> dict:
    booking = request.booking
    clause_book = request.clause_book
    role = request.role
    visible = []
    rejected = Counter()
    for entry in clause_book:
        if not booking.get("venue") or entry["venue"] != booking["venue"]:
            rejected["venue"] += 1
        elif (
            booking.get("day") is None
            or not entry["from_day"] <= booking["day"] <= entry["until_day"]
        ):
            rejected["date"] += 1
        elif entry["audience"] not in ("public", role):
            rejected["permission"] += 1
        else:
            visible.append(entry)
    return {
        "visible_rules": sorted(visible, key=lambda r: r["id"]),
        "filter_stats": dict(rejected),
    }


def make_clause_access_receipt(request: ClauseAccess, output: dict) -> dict:
    if not (
        len(output["visible_rules"]) + sum(output["filter_stats"].values())
        == len(request.clause_book)
    ):
        raise ValueError("clause_access 结果无法与业务输入对账")
    return {
        "filtering": output["filter_stats"],
        "crew_audience": request.role,
        "permitted_reference_ids": [r["id"] for r in output["visible_rules"]],
        "excluded_by_audience": output["filter_stats"].get("permission", 0),
        "excluded_by_run_day": output["filter_stats"].get("date", 0),
        "available_gates": sorted({r["gate"] for r in output["visible_rules"]}),
        "upcoming_effective_rule": min(
            (r["from_day"] for r in output["visible_rules"]), default=None
        ),
    }
