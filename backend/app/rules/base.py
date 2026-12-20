"""Rule engine base classes, finding schemas, and rule registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field

from app.extract import ProjectRecord

Severity = Literal["Critical", "Major", "Minor", "Advisory"]


class EvidenceItem(BaseModel):
    page: int | None = None
    doc_name: str = ""
    chapter: str | None = None
    snippet: str = ""


class Finding(BaseModel):
    rule_id: str
    title: str
    severity: Severity
    code_reference: str
    chapter: str
    message: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class SkippedRule(BaseModel):
    rule_id: str
    note: str


class RuleRunResult(BaseModel):
    findings: list[Finding] = Field(default_factory=list)
    skipped_rules: list[SkippedRule] = Field(default_factory=list)


class Rule(ABC):
    id: str
    title: str
    severity: Severity
    code_reference: str

    @abstractmethod
    def check(self, record: ProjectRecord) -> tuple[list[Finding], str | None]:
        """Return (findings, skip_note). Never raise on null or partial fields."""


_REGISTRY: list[Rule] = []


def register_rule(rule_cls: type[Rule]) -> type[Rule]:
    _REGISTRY.append(rule_cls())
    return rule_cls


def get_registered_rules() -> list[Rule]:
    return list(_REGISTRY)


def run_rules(record: ProjectRecord) -> RuleRunResult:
    findings: list[Finding] = []
    skipped: list[SkippedRule] = []
    for rule in _REGISTRY:
        rule_findings, skip_note = rule.check(record)
        findings.extend(rule_findings)
        if skip_note:
            skipped.append(SkippedRule(rule_id=rule.id, note=skip_note))
    return RuleRunResult(findings=findings, skipped_rules=skipped)
