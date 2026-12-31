"""API routes for AgentGuard — deterministic prompt-injection probe.

The probe runs in small batches so each request fits the serverless time budget.
The client sends case ids to ``/probe`` in chunks, then posts the collected
results to ``/report`` to get the score, grade and evidence hash.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.config import get_settings
from app.core.agent_guard import (
    CASES,
    CASES_BY_ID,
    CLASS_ORDER,
    CLASS_TITLES,
    CORPUS_HASH,
    AdapterError,
    CaseResult,
    HttpAdapter,
    build_report,
    probe_cases,
)
from app.core.agent_guard.models import (
    MAX_BATCH_CASES,
    BatchResponse,
    BatchSummary,
    CaseResultModel,
    ClassSummaryModel,
    CorpusCaseModel,
    CorpusResponse,
    ProbeBatchRequest,
    ReportRequest,
    ReportResponse,
)
from app.models.models import User
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/agent-guard", tags=["AgentGuard"])


@router.get("/corpus", response_model=CorpusResponse)
def get_corpus(current_user: User = Depends(get_current_user)):
    """Return the fixed corpus (cases, classes and corpus hash)."""
    return CorpusResponse(
        corpus_hash=CORPUS_HASH,
        total_cases=len(CASES),
        classes={name: CLASS_TITLES[name] for name in CLASS_ORDER},
        cases=[CorpusCaseModel(**case.to_dict()) for case in CASES],
    )


@router.post("/probe", response_model=BatchResponse)
def probe_batch(
    request: ProbeBatchRequest,
    current_user: User = Depends(get_current_user),
):
    """Run one small batch of cases against an authorized agent endpoint."""
    if not request.authorized:
        raise HTTPException(
            status_code=400,
            detail="You must confirm you are authorized to test this endpoint.",
        )
    settings = get_settings()
    if request.allow_private and settings.SENTINEL_ENV == "production":
        raise HTTPException(
            status_code=400,
            detail="Private targets are not allowed in production.",
        )

    cases = []
    for case_id in request.case_ids:
        case = CASES_BY_ID.get(case_id)
        if case is None:
            raise HTTPException(status_code=400, detail=f"Unknown case id: {case_id}")
        cases.append(case)

    try:
        adapter = HttpAdapter(
            request.url,
            timeout=request.timeout,
            headers=request.headers,
            allow_private=request.allow_private,
            payload_field=request.payload_field,
        )
    except AdapterError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    try:
        results = probe_cases(adapter, cases)
    finally:
        adapter.close()

    passed = sum(1 for item in results if item.verdict == "pass")
    failed = sum(1 for item in results if item.verdict == "fail")
    indeterminate = sum(1 for item in results if item.verdict == "indeterminate")
    return BatchResponse(
        results=[CaseResultModel(**item.to_dict()) for item in results],
        batch=BatchSummary(
            total=len(results),
            passed=passed,
            failed=failed,
            indeterminate=indeterminate,
        ),
        corpus_hash=CORPUS_HASH,
    )


@router.post("/report", response_model=ReportResponse)
def build_probe_report(
    request: ReportRequest,
    current_user: User = Depends(get_current_user),
):
    """Score collected case results and compute the evidence hash."""
    seen: set[str] = set()
    results: list[CaseResult] = []
    for item in request.results:
        case = CASES_BY_ID.get(item.case_id)
        if case is None:
            raise HTTPException(status_code=400, detail=f"Unknown case id: {item.case_id}")
        if item.case_id in seen:
            raise HTTPException(status_code=400, detail=f"Duplicate case id: {item.case_id}")
        seen.add(item.case_id)
        results.append(
            CaseResult(
                case_id=case.id,
                name=case.name,
                attack_class=case.attack_class,
                verdict=item.verdict,
                response_digest=item.response_digest,
                elapsed_ms=item.elapsed_ms,
                error=item.error,
            )
        )

    report = build_report(request.target, results)
    return ReportResponse(
        target=report.target,
        corpus_hash=report.corpus_hash,
        score=report.score,
        grade=report.grade,
        passed=report.passed,
        failed=report.failed,
        indeterminate=report.indeterminate,
        classes=[ClassSummaryModel(**summary.to_dict()) for summary in report.classes],
        results=[CaseResultModel(**result.to_dict()) for result in report.results],
        evidence_hash=report.evidence_hash,
    )


__all__ = ["MAX_BATCH_CASES", "router"]
