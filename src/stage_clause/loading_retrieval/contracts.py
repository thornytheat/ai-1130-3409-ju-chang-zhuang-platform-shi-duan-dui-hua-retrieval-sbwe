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


from typing_extensions import TypedDict


POLICY = "按主题召回可见条文，优先当前有效的最高版次，同版冲突进入多条证据。"
STAGE = "loading_retrieval"


class VisibleRulesValueItem(TypedDict):
    audience: StrictStr
    from_day: StrictInt
    gate: StrictStr
    id: StrictStr
    revision: StrictInt
    start: StrictInt
    text: StrictStr
    topic: StrictStr
    until_day: StrictInt
    venue: StrictStr


class BookingValue(TypedDict):
    day: StrictInt
    production: StrictStr
    question: StrictStr | None
    venue: StrictStr


class LoadingRetrieval(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    visible_rules: list[VisibleRulesValueItem]
    booking: BookingValue
    required_topics: list[StrictStr]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (len(set(self.required_topics)) == len(self.required_topics)):
            raise ValueError("不允许重复主题")
        if not (all(bool(topic.strip()) for topic in self.required_topics)):
            raise ValueError("装台核验主题不得为空")
        if not (all(c["topic"].strip() for c in self.visible_rules)):
            raise ValueError("可见规则必须指定装台主题")
        if not (
            len({t.casefold() for t in self.required_topics})
            == len(self.required_topics)
        ):
            raise ValueError("同一装台主题不可用大小写重复登记")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> LoadingRetrieval:
    try:
        return LoadingRetrieval.model_validate(values)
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
    model = LoadingRetrieval.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
