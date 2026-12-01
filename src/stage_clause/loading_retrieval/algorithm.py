from .contracts import LoadingRetrieval


def calculate(request: LoadingRetrieval) -> dict:
    visible_rules = request.visible_rules
    booking = request.booking
    required_topics = request.required_topics
    by_topic = {}
    for topic in required_topics:
        options = [
            r for r in visible_rules if r["topic"].casefold() == topic.casefold()
        ]
        if not options:
            continue
        version = max(r["revision"] for r in options)
        selected = sorted(
            (row for row in options if row["revision"] == version),
            key=lambda e: e["id"],
        )
        by_topic[topic] = selected
    return {
        "retrieved_topics": sorted(by_topic),
        "rule_hits": [
            {"topic": topic, "sources": rows}
            for topic, rows in sorted(by_topic.items())
        ],
        "asked": booking.get("question"),
    }


def make_loading_retrieval_receipt(request: LoadingRetrieval, output: dict) -> dict:
    if not (set(output["retrieved_topics"]) <= set(request.required_topics)):
        raise ValueError("loading_retrieval 结果无法与业务输入对账")
    return {
        "topic_hits": len(output["retrieved_topics"]),
        "requested_loadin_topics": request.required_topics,
        "unproven_requirement": sorted(
            set(request.required_topics) - set(output["retrieved_topics"])
        ),
        "reference_ids_by_topic": {
            r["topic"]: [d["id"] for d in r["sources"]] for r in output["rule_hits"]
        },
        "coequal_documents": [
            r["topic"] for r in output["rule_hits"] if len(r["sources"]) > 1
        ],
        "retrieved_rule_count": sum(len(r["sources"]) for r in output["rule_hits"]),
        "followup_topic": output["asked"],
    }
