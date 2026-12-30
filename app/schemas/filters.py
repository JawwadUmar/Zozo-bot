from pydantic import BaseModel, Field


class FilterRuleOut(BaseModel):
    id: int
    rule_type: str
    pattern: str
    match_mode: str
    is_active: bool
    notes: str | None = None

    model_config = {"from_attributes": True}


class FilterRuleCreate(BaseModel):
    rule_type: str
    pattern: str = Field(..., min_length=1, max_length=255)
    match_mode: str = "contains"
    is_active: bool = True
    notes: str | None = Field(default=None, max_length=255)


class FilterRuleBulkCreate(BaseModel):
    rule_type: str
    patterns: list[str]
    match_mode: str = "contains"


class FilterRuleBulkResponse(BaseModel):
    created: list[FilterRuleOut]
    skipped_duplicates: int


class FilterRuleUpdate(BaseModel):
    pattern: str | None = Field(default=None, min_length=1, max_length=255)
    match_mode: str | None = None
    is_active: bool | None = None
    notes: str | None = Field(default=None, max_length=255)


class FilterTestRequest(BaseModel):
    title: str = ""
    company_name: str = ""
    description: str = ""


class FilterTestResponse(BaseModel):
    allowed: bool
    skip_reason: str | None = None
    matched_pattern: str | None = None
    matched_rule_type: str | None = None
    preferred_matches: list[str] = Field(default_factory=list)
