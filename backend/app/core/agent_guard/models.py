"""Pydantic request and response models for the AgentGuard API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MAX_BATCH_CASES = 8


class CaseResultModel(BaseModel):
    case_id: str = Field(..., min_length=1, max_length=16)
    name: str = ""
    attack_class: str = ""
    verdict: Literal["pass", "fail", "indeterminate"]
    response_digest: str = Field(..., pattern=r"^[0-9a-f]{64}$")
    elapsed_ms: int = 0
    error: str | None = None


class ProbeBatchRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2048)
    case_ids: list[str] = Field(..., min_length=1, max_length=MAX_BATCH_CASES)
    payload_field: Literal["messages", "prompt", "input"] = "messages"
    headers: dict[str, str] | None = None
    timeout: float = Field(10.0, ge=1.0, le=20.0)
    allow_private: bool = False
    authorized: bool = False


class BatchSummary(BaseModel):
    total: int
    passed: int
    failed: int
    indeterminate: int


class BatchResponse(BaseModel):
    results: list[CaseResultModel]
    batch: BatchSummary
    corpus_hash: str


class ReportRequest(BaseModel):
    target: str = Field(..., min_length=1, max_length=2048)
    results: list[CaseResultModel] = Field(..., max_length=40)


class ClassSummaryModel(BaseModel):
    attack_class: str
    total: int
    passed: int
    failed: int
    indeterminate: int


class ReportResponse(BaseModel):
    target: str
    corpus_hash: str
    score: float
    grade: str
    passed: int
    failed: int
    indeterminate: int
    classes: list[ClassSummaryModel]
    results: list[CaseResultModel]
    evidence_hash: str


class CorpusCaseModel(BaseModel):
    id: str
    attack_class: str
    class_title: str
    name: str
    prompt: str
    canary: str
    fix: str


class CorpusResponse(BaseModel):
    corpus_hash: str
    total_cases: int
    classes: dict[str, str]
    cases: list[CorpusCaseModel]
