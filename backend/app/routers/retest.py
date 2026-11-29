"""替代复测路由：申请替代复测、回执、解封、送检、采纳与追溯。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import substitute_retest as retest

router = APIRouter(prefix="/api/retest", tags=["替代复测"])


class SubstituteApplyPayload(BaseModel):
    report: str
    original_point: str = "S12"
    substitute_point: str
    inaccessibility_note: str
    submitted_by_role: str = "治理队长"
    submitted_by: str = ""


class UnsealPayload(BaseModel):
    report: str
    point: str = "S12"
    note: str = ""


class SubmitPayload(BaseModel):
    report: str
    point: str
    bottle_no: str = ""
    sampled_at: str = ""
    result: dict[str, Any] = Field(default_factory=dict)
    submitted_by: str = ""


class AdoptPayload(BaseModel):
    report: str
    submission: str


class IncompletePayload(BaseModel):
    report: str
    receipt: str
    reason: str
    submission: str = ""


class ContinuePayload(BaseModel):
    report: str


class TracePayload(BaseModel):
    report: str


@router.get("/reports")
def list_reports() -> dict[str, Any]:
    """验收报告清单，含复测状态与采纳瓶号。"""
    return retest.reports_with_retest()


@router.get("/board/{report_ref}")
def retest_board(report_ref: str) -> dict[str, Any]:
    """验收报告的替代复测工作台（报告A6等）。"""
    result = retest.retest_board(report_ref)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.post("/apply")
def apply_substitute_retest(payload: SubstituteApplyPayload) -> dict[str, Any]:
    """治理队提交原点不可采说明，取得替代采样回执。"""
    return retest.apply_substitute_retest(
        payload.report, payload.original_point, payload.substitute_point,
        payload.inaccessibility_note, payload.submitted_by_role, payload.submitted_by,
    )


@router.post("/unseal")
def unseal_point(payload: UnsealPayload) -> dict[str, Any]:
    """替代回执签发后原点解封。"""
    return retest.unseal_point(payload.report, payload.point, payload.note)


@router.post("/submit")
def submit_sample(payload: SubmitPayload) -> dict[str, Any]:
    """原点与替代点同时送检，各自生成送检号和瓶号。"""
    return retest.submit_sample(
        payload.report, payload.point, payload.bottle_no,
        payload.sampled_at, payload.result, payload.submitted_by,
    )


@router.post("/adopt")
def adopt_sample(payload: AdoptPayload) -> dict[str, Any]:
    """采纳唯一一份样本，其余保留送检号。"""
    return retest.adopt_sample(payload.report, payload.submission)


@router.post("/incomplete")
def accept_incomplete_retest(payload: IncompletePayload) -> dict[str, Any]:
    """生态修复凭替代采样回执受理复测未完成原因并接回结果。"""
    return retest.accept_incomplete_retest(
        payload.report, payload.receipt, payload.reason, payload.submission)


@router.post("/continue")
def continue_to_completion(payload: ContinuePayload) -> dict[str, Any]:
    """复测结果接回后，生态修复继续办完工。"""
    return retest.continue_to_completion(payload.report)


@router.post("/trace")
def trace_report_post(payload: TracePayload) -> dict[str, Any]:
    result = retest.traceability(payload.report)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.get("/trace/{report_ref}")
def trace_report(report_ref: str) -> dict[str, Any]:
    """下游报告追溯：封闭时间、原拟用点、送检号和瓶号。"""
    result = retest.traceability(report_ref)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.get("/submissions")
def list_submissions() -> dict[str, Any]:
    """全部送检记录（含未采纳但保留送检号的实物）。"""
    rows = retest._store().ledger("sample_submissions")
    return {"items": rows, "total": len(rows)}
