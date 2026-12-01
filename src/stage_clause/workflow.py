from pydantic import JsonValue

from .turn_bindings import service as turn_bindings
from .clause_access import service as clause_access
from .loading_retrieval import service as loading_retrieval
from .slot_evidence import service as slot_evidence
from .production_reply import service as production_reply
from .documents import read_scenario
from .receipt import seal

STAGES = {
    "turn_bindings": turn_bindings,
    "clause_access": clause_access,
    "loading_retrieval": loading_retrieval,
    "slot_evidence": slot_evidence,
    "production_reply": production_reply,
}
CASE_FIELDS = set(
    [
        "clause_book",
        "fleet_deadline_minute",
        "requested_minute",
        "required_topics",
        "role",
        "turns",
    ]
)


class WorkflowError(ValueError):
    def __init__(self, code, stage=None, fields=None):
        super().__init__(code)
        self.payload = dict(code=code, stage=stage, fields=fields or [])
        self.code = code
        self.fields = self.payload["fields"]


def known_fields():
    return sorted(CASE_FIELDS)


def run(
    values: dict[str, JsonValue], *, stop_at: str | None = None, summary: bool = False
):
    if difference := sorted(CASE_FIELDS ^ values.keys()):
        raise WorkflowError(
            "INVALID_DOCUMENT",
            fields=[
                dict(field=k, kind="missing" if k in CASE_FIELDS else "unexpected")
                for k in difference
            ],
        )
    if stop_at is not None and stop_at not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", stop_at)
    records, document = [], values.copy()
    for stage in STAGES:
        record = probe(stage, document)
        records.append(record)
        document.update(record["data"])
        if stage == stop_at:
            break
    receipt = seal(
        values, records, record["data"], completed=stage == "production_reply"
    )
    return (
        {key: receipt[key] for key in ("result", "receipt_sha256", "completed")}
        if summary
        else receipt
    )


def probe(name, values=None):
    if name not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", name)
    if values is None:
        return run(read_scenario("regular"), stop_at=name)["stages"][-1]
    try:
        return STAGES[name].inspect(values)
    except ValueError as exc:
        raise WorkflowError(
            "STAGE_INPUT_REJECTED", name, getattr(exc, "fields", [])
        ) from exc
