from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "只继承同场地的剧组和业务日；切换场地时必须重新给出这两个字段。"
STAGE = "turn_bindings"


class TurnsValueItem(TypedDict):
    day: NotRequired[StrictInt]
    production: NotRequired[StrictStr]
    question: NotRequired[StrictStr]
    venue: NotRequired[StrictStr]


class TurnBindings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    turns: list[TurnsValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (len(self.turns) <= 12):
            raise ValueError("一次装台问答最多包含十二轮")
        if not (all(t.get("day") is None or t["day"] >= 0 for t in self.turns)):
            raise ValueError("装台业务日期不得为负")
        if not (all(t.get("venue") is None or t["venue"].strip() for t in self.turns)):
            raise ValueError("场馆变更必须带非空名称")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> TurnBindings:
    try:
        return TurnBindings.model_validate(values)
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
    model = TurnBindings.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
