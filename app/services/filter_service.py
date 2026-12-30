from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.enums import FilterMatchMode, FilterRuleType
from app.db.models import FilterRule


@dataclass
class FilterEvaluationResult:
    allowed: bool
    skip_reason: str | None = None
    matched_pattern: str | None = None
    matched_rule_type: str | None = None
    preferred_matches: list[str] = field(default_factory=list)


def validate_pattern(pattern: str, match_mode: str) -> str:
    cleaned = pattern.strip()
    if not cleaned:
        raise ValueError("Filter pattern cannot be empty.")
    if len(cleaned) > 255:
        raise ValueError("Filter pattern cannot exceed 255 characters.")
    if match_mode == FilterMatchMode.REGEX.value:
        try:
            re.compile(cleaned, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"Invalid regular expression: {exc}") from exc
    return cleaned


def _rule_matches(pattern: str, match_mode: str, target: str) -> bool:
    if not target:
        return False
    if match_mode == FilterMatchMode.EXACT.value:
        return target.strip().lower() == pattern.strip().lower()
    if match_mode == FilterMatchMode.REGEX.value:
        try:
            return bool(re.search(pattern, target, re.IGNORECASE))
        except re.error:
            return False
    return pattern.lower() in target.lower()


class FilterService:
    """Manage and evaluate job filtering rules."""

    @staticmethod
    def list_rules(
        session: Session,
        *,
        rule_type: str | None = None,
        active_only: bool = False,
    ) -> list[FilterRule]:
        stmt = select(FilterRule).order_by(FilterRule.rule_type, FilterRule.pattern)
        if rule_type:
            stmt = stmt.where(FilterRule.rule_type == rule_type)
        if active_only:
            stmt = stmt.where(FilterRule.is_active.is_(True))
        return list(session.scalars(stmt).all())

    @staticmethod
    def create_rule(
        session: Session,
        *,
        rule_type: str,
        pattern: str,
        match_mode: str = FilterMatchMode.CONTAINS.value,
        is_active: bool = True,
        notes: str | None = None,
    ) -> FilterRule:
        valid_types = {t.value for t in FilterRuleType}
        if rule_type not in valid_types:
            raise ValueError(f"Invalid rule_type: {rule_type}")
        valid_modes = {m.value for m in FilterMatchMode}
        if match_mode not in valid_modes:
            raise ValueError(f"Invalid match_mode: {match_mode}")
        cleaned = validate_pattern(pattern, match_mode)

        existing = session.scalar(
            select(FilterRule).where(
                FilterRule.rule_type == rule_type,
                FilterRule.pattern == cleaned,
            )
        )
        if existing is not None:
            raise ValueError(f"Filter rule '{cleaned}' already exists for {rule_type}.")

        rule = FilterRule(
            rule_type=rule_type,
            pattern=cleaned,
            match_mode=match_mode,
            is_active=is_active,
            notes=notes,
        )
        session.add(rule)
        session.commit()
        session.refresh(rule)
        return rule

    @staticmethod
    def bulk_create_rules(
        session: Session,
        *,
        rule_type: str,
        patterns: list[str],
        match_mode: str = FilterMatchMode.CONTAINS.value,
    ) -> tuple[list[FilterRule], int]:
        valid_types = {t.value for t in FilterRuleType}
        if rule_type not in valid_types:
            raise ValueError(f"Invalid rule_type: {rule_type}")
        existing_patterns = {
            r.pattern.lower()
            for r in session.scalars(select(FilterRule).where(FilterRule.rule_type == rule_type)).all()
        }
        created: list[FilterRule] = []
        skipped = 0
        for raw in patterns:
            cleaned = raw.strip()
            if not cleaned:
                continue
            validate_pattern(cleaned, match_mode)
            if cleaned.lower() in existing_patterns:
                skipped += 1
                continue
            rule = FilterRule(
                rule_type=rule_type,
                pattern=cleaned,
                match_mode=match_mode,
                is_active=True,
            )
            session.add(rule)
            existing_patterns.add(cleaned.lower())
            created.append(rule)
        session.commit()
        for r in created:
            session.refresh(r)
        return created, skipped

    @staticmethod
    def update_rule(
        session: Session,
        rule_id: int,
        *,
        pattern: str | None = None,
        match_mode: str | None = None,
        is_active: bool | None = None,
        notes: str | None = None,
    ) -> FilterRule | None:
        rule = session.get(FilterRule, rule_id)
        if rule is None:
            return None
        next_mode = match_mode if match_mode is not None else rule.match_mode
        if next_mode not in {m.value for m in FilterMatchMode}:
            raise ValueError(f"Invalid match_mode: {next_mode}")
        next_pattern = validate_pattern(pattern, next_mode) if pattern is not None else validate_pattern(rule.pattern, next_mode)
        rule.pattern = next_pattern
        rule.match_mode = next_mode
        if is_active is not None:
            rule.is_active = is_active
        if notes is not None:
            rule.notes = notes
        session.commit()
        session.refresh(rule)
        return rule

    @staticmethod
    def delete_rule(session: Session, rule_id: int) -> bool:
        rule = session.get(FilterRule, rule_id)
        if rule is None:
            return False
        session.delete(rule)
        session.commit()
        return True

    @classmethod
    def evaluate_job(
        cls,
        session: Session,
        *,
        title: str,
        company_name: str = "",
        description: str = "",
    ) -> FilterEvaluationResult:
        rules = cls.list_rules(session, active_only=True)
        return cls.evaluate_against_rules(
            rules,
            title=title,
            company_name=company_name,
            description=description,
        )

    @staticmethod
    def evaluate_against_rules(
        rules: list[FilterRule],
        *,
        title: str,
        company_name: str = "",
        description: str = "",
    ) -> FilterEvaluationResult:
        active_rules = [r for r in rules if r.is_active]

        for rule in active_rules:
            if rule.rule_type == FilterRuleType.EXCLUDED_COMPANY.value:
                if _rule_matches(rule.pattern, rule.match_mode, company_name):
                    return FilterEvaluationResult(
                        allowed=False,
                        skip_reason="excluded_company",
                        matched_pattern=rule.pattern,
                        matched_rule_type=rule.rule_type,
                    )

        for rule in active_rules:
            if rule.rule_type == FilterRuleType.EXCLUDED_TITLE_KEYWORD.value:
                if _rule_matches(rule.pattern, rule.match_mode, title):
                    return FilterEvaluationResult(
                        allowed=False,
                        skip_reason="excluded_title",
                        matched_pattern=rule.pattern,
                        matched_rule_type=rule.rule_type,
                    )

        for rule in active_rules:
            if rule.rule_type == FilterRuleType.EXCLUDED_DESCRIPTION_KEYWORD.value:
                if _rule_matches(rule.pattern, rule.match_mode, description):
                    return FilterEvaluationResult(
                        allowed=False,
                        skip_reason="excluded_description",
                        matched_pattern=rule.pattern,
                        matched_rule_type=rule.rule_type,
                    )

        combined_text = f"{title}\n{description}".strip()
        required_rules = [r for r in active_rules if r.rule_type == FilterRuleType.REQUIRED_KEYWORD.value]
        if required_rules:
            if not any(_rule_matches(r.pattern, r.match_mode, combined_text) for r in required_rules):
                return FilterEvaluationResult(
                    allowed=False,
                    skip_reason="missing_required_keyword",
                    matched_pattern=", ".join(r.pattern for r in required_rules[:5]),
                    matched_rule_type=FilterRuleType.REQUIRED_KEYWORD.value,
                )

        preferred_matches = [
            r.pattern
            for r in active_rules
            if r.rule_type == FilterRuleType.PREFERRED_KEYWORD.value
            and _rule_matches(r.pattern, r.match_mode, combined_text)
        ]

        return FilterEvaluationResult(allowed=True, preferred_matches=preferred_matches)
