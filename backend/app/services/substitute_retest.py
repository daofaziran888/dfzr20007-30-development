"""修复验收替代复测领域服务。

验收取样点封闭、原点无法进入时，治理队提交原点不可采说明并取得
替代采样回执；解封后原点与替代点可以同时送检，但同一项复测最终
只有一份样本能被验收采纳，另一份保留送检号和瓶号供后续处置。
所有跨模块联动（修复验收、生态修复、底泥治理、采样布点）集中在这里。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any


def _store():
    """延迟取仓库，保证测试 reload 后仍指向最新实例。"""
    from app.store import store as _s
    return _s


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _ok(message: str, **payload: Any) -> dict[str, Any]:
    return {"ok": True, "message": message, **payload}


def _fail(message: str, **payload: Any) -> dict[str, Any]:
    return {"ok": False, "message": message, **payload}


# ============================================================
# 基础查找
# ============================================================

def find_report(ref: Any) -> dict[str, Any] | None:
    """按报告编号（A6）、登记编号或内部 id 找验收报告。"""
    text = str(ref).strip()
    for row in _store().rows("restore_check"):
        if text.casefold() in {
            str(row.get("报告编号", "")).casefold(),
            str(row.get("登记编号", "")).casefold(),
            str(row.get("id", "")),
        }:
            return row
    return None


def find_sample_point(ref: Any) -> dict[str, Any] | None:
    """按点位编号（S12）、登记编号或内部 id 找采样点。"""
    text = str(ref).strip()
    for row in _store().rows("sample_point"):
        if text.casefold() in {
            str(row.get("点位编号", "")).casefold(),
            str(row.get("登记编号", "")).casefold(),
            str(row.get("id", "")),
        }:
            return row
    return None


def find_receipt(ref: Any) -> dict[str, Any] | None:
    text = str(ref).strip()
    for row in _store().ledger("substitute_receipts"):
        if text.casefold() in {
            str(row.get("回执编号", "")).casefold(), str(row.get("id", ""))}:
            return row
    return None


def find_submission(ref: Any) -> dict[str, Any] | None:
    text = str(ref).strip()
    for row in _store().ledger("sample_submissions"):
        if text.casefold() in {
            str(row.get("送检号", "")).casefold(),
            str(row.get("瓶号", "")).casefold(),
            str(row.get("id", "")),
        }:
            return row
    return None


def _active_closure(point: dict[str, Any]) -> dict[str, Any] | None:
    for closure in _store().ledger("point_closures"):
        if (closure.get("采样点id") == point.get("id")
                and closure.get("状态") == "封闭中"):
            return closure
    return None


def _closure_for_report(report: dict[str, Any]) -> dict[str, Any] | None:
    label = _report_label(report)
    for closure in _store().ledger("point_closures"):
        if closure.get("验收报告编号") == label:
            return closure
    return None


def _point_label(point: dict[str, Any]) -> str:
    return str(point.get("点位编号") or point.get("登记编号") or point.get("id"))


def _result_text(ph: str, do: str, ammonia: str) -> str:
    if all(value not in ("待检", "") for value in (ph, do, ammonia)):
        return f"pH{ph} DO{do} NH3-N{ammonia}"
    return "待检"


def _report_label(report: dict[str, Any]) -> str:
    return str(report.get("报告编号") or report.get("登记编号") or report.get("id"))


def _receipts_for_report(report: dict[str, Any]) -> list[dict[str, Any]]:
    label = _report_label(report)
    return [
        row for row in _store().ledger("substitute_receipts")
        if row.get("验收报告") == label and row.get("状态") == "已签发"
    ]


def _submissions_for_report(report: dict[str, Any]) -> list[dict[str, Any]]:
    label = _report_label(report)
    return [
        row for row in _store().ledger("sample_submissions")
        if row.get("验收报告") == label
    ]


def _adopted_for_report(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        row for row in _submissions_for_report(report)
        if row.get("采纳状态") == "已采纳"
    ]


# ============================================================
# 报告工作台
# ============================================================

def retest_board(report_ref: Any) -> dict[str, Any]:
    """返回一份验收报告的替代复测全景，空态也能看到下一步可办事项。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")

    label = _report_label(report)
    original_ref = report.get("_original_point")
    original = find_sample_point(original_ref) if original_ref else None
    receipts = _receipts_for_report(report)
    submissions = _submissions_for_report(report)
    adopted = _adopted_for_report(report)
    closure = _active_closure(original) if original else None
    historical = _closure_for_report(report)
    closure_view = closure or historical or {}

    candidates = []
    if original is not None:
        for point in _store().rows("sample_point"):
            if point.get("id") == original.get("id"):
                continue
            candidates.append({
                "点位编号": point.get("点位编号"),
                "登记编号": point.get("登记编号"),
                "修复河段": point.get("_repair_segment", ""),
                "验收指标": point.get("_acceptance_indicator", ""),
                "状态": point.get("status"),
                "可选": bool(
                    point.get("status") == "已确认"
                    and point.get("_repair_segment") == original.get("_repair_segment")
                    and point.get("_acceptance_indicator") == original.get("_acceptance_indicator")
                ),
            })

    return _ok(
        "替代复测工作台已加载",
        report=report,
        验收报告=label,
        复测状态=report.get("_retest_status", "待复测"),
        原拟用点=None if original is None else {
            "点位编号": original.get("点位编号"),
            "登记编号": original.get("登记编号"),
            "修复河段": original.get("_repair_segment", ""),
            "验收指标": original.get("_acceptance_indicator", ""),
            "封闭状态": "封闭中" if closure else "开放",
            "封闭时间": closure_view.get("封闭时间"),
            "标牌状态": closure_view.get("标牌", "已撤走"),
        },
        替代点候选=candidates,
        替代申请=[
            row for row in _store().ledger("substitute_applications")
            if row.get("验收报告") == label
        ],
        替代采样回执=receipts,
        送检记录=submissions,
        已采纳送检号=adopted[0].get("送检号") if adopted else None,
        已采纳瓶号=adopted[0].get("瓶号") if adopted else None,
        采纳样本数=len(adopted),
        可继续办理=_next_actions(report, original, receipts, submissions, adopted),
        下游追溯=traceability(report).get("追溯", {}),
    )


def _next_actions(
    report: dict[str, Any],
    original: dict[str, Any] | None,
    receipts: list[dict[str, Any]],
    submissions: list[dict[str, Any]],
    adopted: list[dict[str, Any]],
) -> list[str]:
    actions: list[str] = []
    if original is not None and _active_closure(original) and not receipts:
        actions.append("申请替代复测（取替代采样回执）")
    if original is not None and _active_closure(original) and receipts:
        actions.append("原点解封后可同时送检")
    if receipts and not adopted:
        actions.append("原点与替代点提交送检")
    if submissions and not adopted:
        actions.append("核对瓶号并采纳一份样本")
    if adopted:
        actions.append("依据采纳样本签发验收")
    if not actions:
        actions.append("查看报告追溯信息")
    return actions


# ============================================================
# 申请替代复测 -> 替代采样回执
# ============================================================

def apply_substitute_retest(
    report_ref: Any,
    original_ref: Any,
    substitute_ref: Any,
    inaccessibility_note: str,
    submitted_by_role: str = "治理队长",
    submitted_by: str = "",
) -> dict[str, Any]:
    """治理队提交原点不可采说明，校验通过后签发替代采样回执。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")

    original = find_sample_point(original_ref)
    substitute = find_sample_point(substitute_ref)
    if original is None or substitute is None:
        return _fail("原点或替代点不存在，无法申请替代复测")

    checks = {
        "same_segment": substitute.get("_repair_segment") == original.get("_repair_segment"),
        "same_indicator": substitute.get("_acceptance_indicator") == original.get("_acceptance_indicator"),
        "point_confirmed": substitute.get("status") == "已确认",
        "different_point": substitute.get("id") != original.get("id"),
        "original_closed": _active_closure(original) is not None,
        "report_segment": substitute.get("_repair_segment") == report.get("_repair_segment"),
        "governance_role": submitted_by_role in {"治理队长", "治理队", "治理队长（治理队）"},
        "has_note": bool(str(inaccessibility_note or "").strip()),
    }
    if not checks["governance_role"]:
        return _fail("只有治理队可以提交原点不可采说明", checks=checks)
    if not checks["has_note"]:
        return _fail("缺少原点不可采说明", checks=checks)
    if not checks["original_closed"]:
        return _fail("原点当前可以取样，无需替代复测", checks=checks)
    if not checks["different_point"]:
        return _fail("替代点不能与原点相同", checks=checks)
    if not checks["point_confirmed"]:
        return _fail("替代点尚未确认，不能作为替代采样点", checks=checks)
    if not checks["same_segment"] or not checks["report_segment"]:
        return _fail("替代点不在原修复责任河段内", checks=checks)
    if not checks["same_indicator"]:
        return _fail("替代点不能代表同一验收指标", checks=checks)

    existing = [
        row for row in _receipts_for_report(report)
        if row.get("替代点") == _point_label(substitute)
    ]
    if existing:
        return _fail(
            "该验收报告已取得替代采样回执，无需重复申请",
            receipt=existing[0], checks=checks,
        )

    closure = _active_closure(original) or {}
    store = _store()
    app_id = store.next_id("substitute_applications")
    application = {
        "id": app_id,
        "申请编号": f"SUBA-{app_id:04d}",
        "验收报告": _report_label(report),
        "验收报告登记编号": report.get("登记编号", ""),
        "原拟用点": _point_label(original),
        "原拟用点登记编号": original.get("登记编号", ""),
        "替代点": _point_label(substitute),
        "替代点登记编号": substitute.get("登记编号", ""),
        "修复河段": substitute.get("_repair_segment", ""),
        "验收指标": substitute.get("_acceptance_indicator", ""),
        "不可采说明": str(inaccessibility_note).strip(),
        "提交角色": "治理队长",
        "提交人": submitted_by or substitute.get("负责人", ""),
        "提交时间": _now(),
        "状态": "已受理",
    }
    store.ledger("substitute_applications").append(application)

    receipt_id = store.next_id("substitute_receipts")
    receipt = {
        "id": receipt_id,
        "回执编号": f"SUBR-{receipt_id:04d}",
        "替代采样回执": f"SUBR-{receipt_id:04d}",
        "申请编号": application["申请编号"],
        "验收报告": _report_label(report),
        "验收报告登记编号": report.get("登记编号", ""),
        "原拟用点": _point_label(original),
        "原拟用点登记编号": original.get("登记编号", ""),
        "替代点": _point_label(substitute),
        "替代点登记编号": substitute.get("登记编号", ""),
        "修复河段": substitute.get("_repair_segment", ""),
        "验收指标": substitute.get("_acceptance_indicator", ""),
        "封闭时间": closure.get("封闭时间"),
        "封闭原因": closure.get("封闭原因", ""),
        "原拟用点标牌": closure.get("标牌", ""),
        "签发时间": _now(),
        "状态": "已签发",
        "备注说明": "凭本回执可在替代点采样送检，并用于受理复测未完成原因",
    }
    store.ledger("substitute_receipts").append(receipt)
    application["回执编号"] = receipt["回执编号"]

    report["_substitute_receipt_no"] = receipt["回执编号"]
    report["_original_point"] = _point_label(original)
    report["_substitute_point"] = _point_label(substitute)
    report["_retest_status"] = "已取得替代采样回执"

    return _ok(
        "替代复测申请已受理，替代采样回执已签发",
        application=application,
        receipt=receipt,
        回执编号=receipt["回执编号"],
        替代采样回执=receipt,
        checks=checks,
    )


# ============================================================
# 原点解封
# ============================================================

def unseal_point(report_ref: Any, point_ref: Any = "S12", note: str = "") -> dict[str, Any]:
    """替代回执签发后解封原点；不会新增或减少可采纳样本。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")
    point = find_sample_point(point_ref)
    if point is None:
        return _fail(f"采样点{point_ref}不存在")

    closure = _active_closure(point)
    if closure is None:
        return _ok(
            f"{_point_label(point)}已处于开放状态",
            point=point, closure=None, 标牌状态="已撤走",
        )

    receipts = [
        row for row in _receipts_for_report(report)
        if row.get("原拟用点") == _point_label(point)
    ]
    if not receipts:
        return _fail(
            "尚未取得替代采样回执，不能先解封原点；请先在替代点领取替代单",
            point=point, closure=closure,
        )

    closure["状态"] = "已解封"
    closure["解封时间"] = _now()
    closure["标牌"] = "已撤走"
    closure["解封说明"] = note or "替代采样回执已签发，原点具备通行条件"
    point["_access_status"] = "开放"
    point["_reopened_at"] = closure["解封时间"]
    point["_sign_status"] = "已撤走"
    report["_original_unsealed_at"] = closure["解封时间"]

    return _ok(
        f"{_point_label(point)}已解封，禁止靠岸标牌已撤走",
        point=point, closure=closure, 标牌状态="已撤走",
        回执编号=receipts[0].get("回执编号"),
    )


# ============================================================
# 送检
# ============================================================

def submit_sample(
    report_ref: Any,
    point_ref: Any,
    bottle_no: str = "",
    sampled_at: str = "",
    result: dict[str, Any] | None = None,
    submitted_by: str = "",
) -> dict[str, Any]:
    """原点解封后与替代点可同时提交送检，各自生成送检号和瓶号。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")
    point = find_sample_point(point_ref)
    if point is None:
        return _fail(f"采样点{point_ref}不存在")

    label = _report_label(report)
    point_label = _point_label(point)
    original_label = str(report.get("_original_point") or "S12")
    substitute_label = report.get("_substitute_point")
    receipt = None
    if point_label == substitute_label:
        source = "替代点"
        receipt = next(
            (row for row in _receipts_for_report(report)
             if row.get("替代点") == point_label),
            None,
        )
        if receipt is None:
            return _fail("替代点尚未取得替代采样回执，不能送检")
    elif point_label == original_label:
        source = "原点"
        if _active_closure(point) is not None:
            return _fail(f"{point_label}仍在封闭中，不能送检")
    else:
        return _fail(
            f"{point_label}不是本验收报告的原点或已签发回执的替代点，不能送检"
        )

    if source == "原点" and _receipts_for_report(report):
        receipt = next(
            (row for row in _receipts_for_report(report)
             if row.get("原拟用点") == point_label),
            None,
        )

    store = _store()
    sub_id = store.next_id("sample_submissions")
    bottle = str(bottle_no or "").strip()
    if not bottle:
        used = {row.get("瓶号") for row in store.ledger("sample_submissions")}
        seq = 1
        while f"BTL-{point_label}-{seq:03d}" in used:
            seq += 1
        bottle = f"BTL-{point_label}-{seq:03d}"
    elif any(row.get("瓶号") == bottle for row in store.ledger("sample_submissions")):
        return _fail(f"瓶号{bottle}已被占用，不能重复送检")

    values = result or {}
    ph = str(values.get("pH值", values.get("pH", "待检")))
    do = str(values.get("溶解氧", "待检"))
    ammonia = str(values.get("氨氮浓度", "待检"))
    result_text = _result_text(ph, do, ammonia)

    submission = {
        "id": sub_id,
        "送检号": f"SEND-{sub_id:04d}",
        "瓶号": bottle,
        "验收报告": label,
        "验收报告登记编号": report.get("登记编号", ""),
        "点位编号": point_label,
        "采样点id": point.get("id"),
        "来源": source,
        "回执编号": receipt.get("回执编号") if receipt else None,
        "采样时间": sampled_at or _now(),
        "送检时间": _now(),
        "pH值": ph,
        "溶解氧": do,
        "氨氮浓度": ammonia,
        "检测结果": result_text,
        "提交人": submitted_by or point.get("负责人", ""),
        "状态": "已送检",
        "采纳状态": "待采纳",
        "实物状态": "在库待验收",
        "备注说明": "替代点送检" if source == "替代点" else "原点解封后送检",
    }
    store.ledger("sample_submissions").append(submission)
    already_adopted = _adopted_for_report(report)
    if already_adopted:
        # 同一项复测已有采纳样本：新到的瓶仍保留送检号，但不再具备采纳资格。
        submission["状态"] = "未采纳"
        submission["采纳状态"] = "未采纳"
        submission["实物状态"] = "留样待后续处置"
        submission["备注说明"] = (
            f"同一项复测已采纳{already_adopted[0].get('送检号')}，"
            f"本瓶保留送检号{submission['送检号']}、瓶号{bottle}供后续处置"
        )
    if not already_adopted:
        report["_retest_status"] = (
            "已有两份样本待采纳"
            if len(_submissions_for_report(report)) >= 2
            else "已有样本待采纳"
        )

    return _ok(
        f"{source}样本已送检，送检号{submission['送检号']}，瓶号{bottle}",
        submission=submission,
        送检号=submission["送检号"],
        瓶号=bottle,
    )


# ============================================================
# 采纳：同一项复测只采纳一份
# ============================================================

def adopt_sample(report_ref: Any, submission_ref: Any) -> dict[str, Any]:
    """采纳一份样本；其他样本保留送检号与瓶号，仅标记未采纳。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")
    submission = find_submission(submission_ref)
    if submission is None:
        return _fail(f"送检记录{submission_ref}不存在")

    label = _report_label(report)
    if submission.get("验收报告") != label:
        return _fail("该送检样本不属于这份验收报告")

    adopted = _adopted_for_report(report)
    if adopted and adopted[0].get("id") != submission.get("id"):
        return _fail(
            "同一项复测只能采纳一份样本，已采纳"
            f"{adopted[0].get('送检号')}（瓶号{adopted[0].get('瓶号')}）",
            adopted=adopted[0],
        )
    if adopted and adopted[0].get("id") == submission.get("id"):
        return _ok(
            f"样本{submission.get('送检号')}已是本报告采纳样本",
            submission=submission, adopted=submission, 采纳样本数=1,
            submissions=_submissions_for_report(report),
        )

    if submission.get("来源") == "替代点" and not submission.get("回执编号"):
        return _fail("替代点样本缺少替代采样回执，不能被验收采纳")

    for row in _submissions_for_report(report):
        if row.get("id") == submission.get("id"):
            row["状态"] = "已采纳"
            row["采纳状态"] = "已采纳"
            row["实物状态"] = "验收留样"
            row["采纳时间"] = _now()
        else:
            if row.get("采纳状态") == "已采纳":
                row["采纳状态"] = "未采纳"
            row["状态"] = "未采纳"
            row["采纳状态"] = "未采纳"
            row["实物状态"] = "留样待后续处置"
            row["备注说明"] = (
                f"同一项复测已采纳{submission.get('送检号')}，本瓶保留送检号"
                f"{row.get('送检号')}、瓶号{row.get('瓶号')}供后续处置"
            )

    report["水质复测"] = submission.get("检测结果", "待检")
    report["_adopted_submission_no"] = submission.get("送检号")
    report["_adopted_bottle_no"] = submission.get("瓶号")
    report["_adopted_point"] = submission.get("点位编号")
    report["_adopted_at"] = _now()
    report["_retest_status"] = "复测已完成（已采纳一份样本）"

    return _ok(
        f"已采纳{submission.get('送检号')}（瓶号{submission.get('瓶号')}），"
        "另一份样本保留送检号供后续处置",
        submission=submission,
        adopted=submission,
        已采纳送检号=submission.get("送检号"),
        已采纳瓶号=submission.get("瓶号"),
        采纳样本数=1,
        submissions=_submissions_for_report(report),
    )


# ============================================================
# 复测未完成原因受理 / 接回替代点结果
# ============================================================

def accept_incomplete_retest(
    report_ref: Any,
    receipt_ref: Any,
    reason: str,
    submission_ref: Any = "",
) -> dict[str, Any]:
    """生态修复凭替代采样回执受理复测未完成原因，并接回替代点结果。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")
    receipt = find_receipt(receipt_ref)
    if receipt is None:
        return _fail(f"替代采样回执{receipt_ref}不存在")
    if receipt.get("验收报告") != _report_label(report):
        return _fail("替代采样回执不属于这份验收报告")
    if not str(reason or "").strip():
        return _fail("请填写复测未完成原因")

    store = _store()
    report["_retest_status"] = "复测未完成原因已受理"
    report["_retest_incomplete_reason"] = str(reason).strip()
    report["_substitute_receipt_no"] = receipt.get("回执编号")

    candidates = [
        row for row in _submissions_for_report(report)
        if row.get("来源") == "替代点"
    ]
    linked = None
    if submission_ref:
        linked = find_submission(submission_ref)
        if linked is not None and linked.get("验收报告") != _report_label(report):
            linked = None
    elif candidates:
        linked = max(candidates, key=lambda row: row.get("id", 0))

    if linked is not None:
        report["水质复测"] = linked.get("检测结果", "待检")
        report["_linked_submission_no"] = linked.get("送检号")
        report["_linked_bottle_no"] = linked.get("瓶号")
        report["_retest_status"] = "已接回替代点结果，可继续办完工"

    eco = None
    eco_id = report.get("_eco_restore_id")
    for row in store.rows("eco_restore"):
        if row.get("id") == eco_id:
            eco = row
            break
    if eco is not None:
        eco["_retest_receipt_no"] = receipt.get("回执编号")
        eco["_retest_status"] = report.get("_retest_status")
        eco["_retest_resume"] = "可继续办完工"
        if linked is not None:
            eco["_linked_submission_no"] = linked.get("送检号")

    can_proceed = linked is not None or bool(_adopted_for_report(report))
    return _ok(
        "复测未完成原因已受理" + ("，替代点结果已接回" if linked else ""),
        report=report,
        receipt=receipt,
        linked_submission=linked,
        复测状态=report.get("_retest_status"),
        可继续办完工=can_proceed,
        下一步="签发验收" if can_proceed else "等待替代点送检结果",
        eco_restore=eco,
    )


# ============================================================
# 接回结果后继续办完工
# ============================================================

def continue_to_completion(report_ref: Any) -> dict[str, Any]:
    """复测结果接回后，把修复项目推进到可办完工。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")

    linked = report.get("_linked_submission_no")
    adopted = _adopted_for_report(report)
    if not linked and adopted:
        linked = adopted[0].get("送检号")
    if not linked:
        return _fail("尚未接回替代点复测结果，不能办完工", 复测状态=report.get("_retest_status"))

    eco = None
    for row in _store().rows("eco_restore"):
        if row.get("id") == report.get("_eco_restore_id"):
            eco = row
            break
    if eco is not None:
        eco["_retest_status"] = "复测结果已接回"
        eco["_retest_resume"] = "已办完工"
        eco["_construction_status"] = "已办完工"
        eco["_linked_submission_no"] = linked
    report["_retest_status"] = "复测结果已接回，可办完工"
    report["_construction_status"] = "可办完工"

    return _ok(
        "复测结果已接回，修复项目可以继续办完工",
        report=report,
        生态修复=eco,
        送检号=linked,
        采纳瓶号=(adopted[0].get("瓶号") if adopted else None),
    )


# ============================================================
# 报告清单（前端选择用）
# ============================================================

def reports_with_retest() -> dict[str, Any]:
    reports = []
    for report in _store().rows("restore_check"):
        label = str(report.get("报告编号") or report.get("登记编号") or report.get("id"))
        adopted = _adopted_for_report(report)
        reports.append({
            "报告编号": label,
            "登记编号": report.get("登记编号"),
            "验收日期": report.get("验收日期"),
            "状态": report.get("status"),
            "水质复测": report.get("水质复测"),
            "复测状态": report.get("_retest_status", "待复测"),
            "原拟用点": report.get("_original_point"),
            "替代点": report.get("_substitute_point"),
            "采纳瓶号": adopted[0].get("瓶号") if adopted else None,
            "使用替代样本": bool(adopted and adopted[0].get("来源") == "替代点"),
        })
    return _ok("验收报告清单已加载", items=reports, total=len(reports))


# ============================================================
# 签发验收前的样本采纳校验
# ============================================================

def acceptance_gate(report: dict[str, Any]) -> dict[str, Any]:
    """签发验收时校验：复测只采纳一份，且替代样本必须有回执。"""
    label = _report_label(report)
    submissions = _submissions_for_report(report)
    adopted = _adopted_for_report(report)

    if len(adopted) > 1:
        return _fail(
            "同一项复测存在多份被采纳的样本，必须先核对并只保留一份",
            adopted=adopted,
        )
    if submissions and not adopted:
        return _fail(
            f"报告{label}已有{len(submissions)}份送检样本，请先核对瓶号并采纳一份",
            submissions=submissions,
        )
    if adopted and adopted[0].get("来源") == "替代点" and not adopted[0].get("回执编号"):
        return _fail("替代点样本缺少替代采样回执，不能用于验收")
    if report.get("_retest_status") == "复测未完成原因已受理" and not adopted:
        return _fail("复测未完成原因已受理，需接回替代点结果后才能签发验收")
    if report.get("_original_point") and not adopted and not report.get("_linked_submission_no"):
        return _fail(
            f"报告{label}的验收水质复测尚未完成，请先按替代复测流程取得可用样本",
            receipt=report.get("_substitute_receipt_no"),
        )
    receipt_no = report.get("_substitute_receipt_no")
    if receipt_no and not adopted and not report.get("_linked_submission_no"):
        return _fail(
            f"报告{label}已取得替代采样回执{receipt_no}，但复测结果尚未接回，"
            "请先受理复测未完成原因并接回替代点结果",
            receipt=receipt_no,
        )
    return _ok("样本采纳校验通过", adopted=adopted[0] if adopted else None)


# ============================================================
# 下游追溯：封闭时间 + 原拟用点
# ============================================================

def traceability(report_ref: Any) -> dict[str, Any]:
    """历史报告使用替代样本时，可查封闭时间、原拟用点和全部送检号。"""
    report = find_report(report_ref)
    if report is None:
        return _fail(f"验收报告{report_ref}不存在")

    label = _report_label(report)
    receipts = [
        row for row in _store().ledger("substitute_receipts")
        if row.get("验收报告") == label
    ]
    closures = [
        row for row in _store().ledger("point_closures")
        if row.get("验收报告编号") == label
    ]
    submissions = _submissions_for_report(report)
    adopted = _adopted_for_report(report)
    used_substitute = bool(adopted and adopted[0].get("来源") == "替代点")

    closure = closures[0] if closures else {}
    receipt = receipts[-1] if receipts else {}
    trace = {
        "验收报告": label,
        "使用替代样本": used_substitute,
        "原拟用点": receipt.get("原拟用点") or report.get("_original_point"),
        "替代点": receipt.get("替代点") or report.get("_substitute_point"),
        "封闭时间": closure.get("封闭时间") or receipt.get("封闭时间"),
        "封闭原因": closure.get("封闭原因") or receipt.get("封闭原因"),
        "解封时间": closure.get("解封时间"),
        "标牌状态": closure.get("标牌"),
        "替代采样回执": receipt.get("回执编号"),
        "采纳送检号": adopted[0].get("送检号") if adopted else None,
        "采纳瓶号": adopted[0].get("瓶号") if adopted else None,
        "全部送检记录": [
            {
                "送检号": row.get("送检号"),
                "瓶号": row.get("瓶号"),
                "点位编号": row.get("点位编号"),
                "来源": row.get("来源"),
                "采纳状态": row.get("采纳状态"),
                "实物状态": row.get("实物状态"),
            }
            for row in submissions
        ],
    }
    return _ok("追溯信息已生成", 追溯=trace)
