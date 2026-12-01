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


POLICY = "先根据场馆、适用日和角色限定可搜索条款，留存每类截断数量。"
STAGE = "clause_access"


class BookingValue(TypedDict):
    day: StrictInt
    production: StrictStr
    question: StrictStr
    venue: StrictStr


class ClauseBookValueItem(TypedDict):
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


class ClauseAccess(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    booking: BookingValue
    clause_book: list[ClauseBookValueItem]
    role: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            bool(self.role.strip())
            and all(r["from_day"] <= r["until_day"] for r in self.clause_book)
        ):
            raise ValueError("角色不能为空且条文日期顺序必须有效")
        if not (
            all(0 <= d["start"] < 1440 and d["revision"] >= 1 for d in self.clause_book)
        ):
            raise ValueError("进场条文版次或日内时刻非法")
        if not (len({d["id"] for d in self.clause_book}) == len(self.clause_book)):
            raise ValueError("场地方条文编号必须唯一")
        if not (all(doc["topic"].strip() for doc in self.clause_book)):
            raise ValueError("装台规则缺少适用主题")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ClauseAccess:
    try:
        return ClauseAccess.model_validate(values)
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
    model = ClauseAccess.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
