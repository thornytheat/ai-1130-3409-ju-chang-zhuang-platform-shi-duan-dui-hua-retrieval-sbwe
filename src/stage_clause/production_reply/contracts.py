from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = (
    "只有完整上下文和逐项证据均许可时发出装台答复，否则出筹备交接单。"
    "原定时间没有共用窗口时，先看车队最晚进场时间再改约，赶不上就转筹备。"
)
STAGE = "production_reply"


class BookingValue(TypedDict):
    day: StrictInt
    production: StrictStr | None
    question: StrictStr
    venue: StrictStr


class EvidenceValueItem(TypedDict):
    citations: list[JsonValue]
    gate: StrictStr | None
    start: NotRequired[StrictInt | None]
    state: StrictStr
    topic: StrictStr


class ProductionReply(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    booking: BookingValue
    evidence: list[EvidenceValueItem]
    requested_minute: StrictInt
    fleet_deadline_minute: StrictInt | None

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (0 <= self.requested_minute <= 1439):
            raise ValueError("请输入日内分钟")
        if not (
            self.fleet_deadline_minute is None
            or 0 <= self.fleet_deadline_minute <= 1439
        ):
            raise ValueError("车队最晚进场时间必须位于当日范围")
        if not (len({e["topic"] for e in self.evidence}) == len(self.evidence)):
            raise ValueError("装台答复的主题证据需逐项唯一")
        if not (
            all(
                r["state"] in ("missing", "conflict", "allowed", "too-early")
                for r in self.evidence
            )
        ):
            raise ValueError("发现无法解释的装台业务态")
        if not (all(not row["gate"] or row["citations"] for row in self.evidence)):
            raise ValueError("开放的装台门须留存可核验条文")
        if not (
            all(
                (row.get("start") is None)
                or (
                    0 <= row["start"] <= 1439
                    and row["gate"] is not None
                )
                for row in self.evidence
            )
        ):
            raise ValueError("证据开放分钟必须位于当日范围且与门位成对")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ProductionReply:
    try:
        return ProductionReply.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = ProductionReply.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
