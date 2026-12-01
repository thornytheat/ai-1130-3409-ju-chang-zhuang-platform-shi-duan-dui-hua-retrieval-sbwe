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


from typing_extensions import TypedDict


POLICY = "把时点需求与每个主题的高版规则逐项对照，条款冲突和没证据分别记录。"
STAGE = "slot_evidence"


class RuleHitsValueItem(TypedDict):
    sources: list[JsonValue]
    topic: StrictStr


class SlotEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    rule_hits: list[RuleHitsValueItem]
    required_topics: list[StrictStr]
    requested_minute: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (0 <= self.requested_minute < 1440):
            raise ValueError("分钟必须位于当日范围")
        if not (len({r["topic"] for r in self.rule_hits}) == len(self.rule_hits)):
            raise ValueError("每项装台申请仅可有一组规则")
        if not (
            all(
                all(0 <= s["start"] < 1440 for s in r["sources"])
                for r in self.rule_hits
            )
        ):
            raise ValueError("条文证明的开始分钟越界")
        if not (
            set(row["topic"] for row in self.rule_hits) <= set(self.required_topics)
        ):
            raise ValueError("返回的装台引用必须对应请求主题")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> SlotEvidence:
    try:
        return SlotEvidence.model_validate(values)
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
    model = SlotEvidence.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
