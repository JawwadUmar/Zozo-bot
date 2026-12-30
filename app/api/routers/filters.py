from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.filters import (
    FilterRuleBulkCreate,
    FilterRuleBulkResponse,
    FilterRuleCreate,
    FilterRuleOut,
    FilterRuleUpdate,
    FilterTestRequest,
    FilterTestResponse,
)
from app.services.filter_service import FilterService

router = APIRouter(prefix="/filters", tags=["filters"])


@router.get("", response_model=list[FilterRuleOut])
def list_filter_rules(
    rule_type: str | None = Query(default=None),
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[FilterRuleOut]:
    rules = FilterService.list_rules(db, rule_type=rule_type, active_only=active_only)
    return [FilterRuleOut.model_validate(r) for r in rules]


@router.post("", response_model=FilterRuleOut, status_code=201)
def create_filter_rule(
    body: FilterRuleCreate,
    db: Session = Depends(get_db),
) -> FilterRuleOut:
    try:
        rule = FilterService.create_rule(
            db,
            rule_type=body.rule_type,
            pattern=body.pattern,
            match_mode=body.match_mode,
            is_active=body.is_active,
            notes=body.notes,
        )
        return FilterRuleOut.model_validate(rule)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/bulk", response_model=FilterRuleBulkResponse, status_code=201)
def bulk_create_filter_rules(
    body: FilterRuleBulkCreate,
    db: Session = Depends(get_db),
) -> FilterRuleBulkResponse:
    try:
        created, skipped = FilterService.bulk_create_rules(
            db,
            rule_type=body.rule_type,
            patterns=body.patterns,
            match_mode=body.match_mode,
        )
        return FilterRuleBulkResponse(
            created=[FilterRuleOut.model_validate(r) for r in created],
            skipped_duplicates=skipped,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{rule_id}", response_model=FilterRuleOut)
def update_filter_rule(
    rule_id: int,
    body: FilterRuleUpdate,
    db: Session = Depends(get_db),
) -> FilterRuleOut:
    try:
        rule = FilterService.update_rule(
            db,
            rule_id,
            pattern=body.pattern,
            match_mode=body.match_mode,
            is_active=body.is_active,
            notes=body.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if rule is None:
        raise HTTPException(status_code=404, detail="Filter rule not found.")
    return FilterRuleOut.model_validate(rule)


@router.delete("/{rule_id}", response_model=MessageResponse)
def delete_filter_rule(
    rule_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    deleted = FilterService.delete_rule(db, rule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Filter rule not found.")
    return MessageResponse(ok=True, message="Filter rule deleted.")


@router.post("/test", response_model=FilterTestResponse)
def test_filter_rules(
    body: FilterTestRequest,
    db: Session = Depends(get_db),
) -> FilterTestResponse:
    res = FilterService.evaluate_job(
        db,
        title=body.title,
        company_name=body.company_name,
        description=body.description,
    )
    return FilterTestResponse(
        allowed=res.allowed,
        skip_reason=res.skip_reason,
        matched_pattern=res.matched_pattern,
        matched_rule_type=res.matched_rule_type,
        preferred_matches=res.preferred_matches,
    )
