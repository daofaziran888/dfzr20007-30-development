"""替代复测流程测试：原点封闭、替代回执、双瓶送检、单一采纳与追溯。"""
from __future__ import annotations


def _apply(client, **overrides):
    payload = {
        "report": "A6",
        "original_point": "S12",
        "substitute_point": "S17",
        "inaccessibility_note": "S12岸坡受损，取水位置无法进入，禁止靠岸标牌未撤走",
        "submitted_by_role": "治理队长",
    }
    payload.update(overrides)
    return client.post("/api/retest/apply", json=payload).json()


def _submit(client, point, bottle, ph="7.2", do="6.7", ammonia="0.30"):
    return client.post("/api/retest/submit", json={
        "report": "A6",
        "point": point,
        "bottle_no": bottle,
        "result": {"pH值": ph, "溶解氧": do, "氨氮浓度": ammonia},
    }).json()


class TestRetestBoard:
    def test_board_exposes_closure_and_next_steps(self, client):
        data = client.get("/api/retest/board/A6").json()
        assert data["ok"] is True
        assert data["原拟用点"]["点位编号"] == "S12"
        assert data["原拟用点"]["封闭状态"] == "封闭中"
        assert data["原拟用点"]["标牌状态"] == "未撤走"
        assert data["原拟用点"]["封闭时间"] == "2026-11-26 08:00:00"
        # 空态也要给出可继续办的事项，而不是只有一条空列表。
        assert data["可继续办理"]
        assert "申请替代复测（取替代采样回执）" in data["可继续办理"]

    def test_board_marks_substitute_candidate(self, client):
        data = client.get("/api/retest/board/A6").json()
        candidates = {item["点位编号"]: item for item in data["替代点候选"] if item["点位编号"]}
        assert candidates["S17"]["可选"] is True
        assert candidates["S17"]["修复河段"] == "清清河右岸K3+200—K3+800 清淤修复段"

    def test_board_unknown_report(self, client):
        assert client.get("/api/retest/board/NOPE").status_code == 404


class TestSubstituteApplication:
    def test_governance_team_gets_receipt(self, client):
        data = _apply(client)
        assert data["ok"] is True
        assert data["回执编号"].startswith("SUBR-")
        assert data["receipt"]["原拟用点"] == "S12"
        assert data["receipt"]["替代点"] == "S17"
        assert data["receipt"]["封闭时间"] == "2026-11-26 08:00:00"

    def test_only_governance_team_can_apply(self, client):
        data = _apply(client, submitted_by_role="检测员")
        assert data["ok"] is False
        assert "治理队" in data["message"]

    def test_requires_inaccessibility_note(self, client):
        data = _apply(client, inaccessibility_note="   ")
        assert data["ok"] is False
        assert "不可采说明" in data["message"]

    def test_substitute_must_be_in_same_repair_segment(self, client):
        data = _apply(client, substitute_point="SAMP-0001")
        assert data["ok"] is False

    def test_substitute_must_exist(self, client):
        data = _apply(client, substitute_point="S99")
        assert data["ok"] is False
        assert "不存在" in data["message"]

    def test_duplicate_receipt_prevented(self, client):
        assert _apply(client)["ok"] is True
        again = _apply(client)
        assert again["ok"] is False
        assert "无需重复申请" in again["message"]


class TestUnseal:
    def test_cannot_unseal_before_receipt(self, client):
        data = client.post("/api/retest/unseal", json={"report": "A6", "point": "S12"}).json()
        assert data["ok"] is False
        assert "替代采样回执" in data["message"]

    def test_unseal_after_receipt_clears_sign(self, client):
        assert _apply(client)["ok"]
        data = client.post("/api/retest/unseal", json={"report": "A6", "point": "S12"}).json()
        assert data["ok"] is True
        assert data["标牌状态"] == "已撤走"
        assert data["closure"]["状态"] == "已解封"


class TestDualSubmissionAndSingleAdoption:
    def _prepare(self, client):
        assert _apply(client)["ok"]
        assert client.post("/api/retest/unseal", json={"report": "A6", "point": "S12"}).json()["ok"]
        first = _submit(client, "S17", "BTL-S17-002")
        second = _submit(client, "S12", "BTL-S12-002")
        assert first["ok"] and second["ok"]
        return first["送检号"], second["送检号"]

    def test_both_points_can_submit_after_unseal(self, client):
        s17, s12 = self._prepare(client)
        submissions = client.get("/api/retest/board/A6").json()["送检记录"]
        assert {row["点位编号"] for row in submissions} == {"S12", "S17"}
        assert {row["瓶号"] for row in submissions} == {"BTL-S17-002", "BTL-S12-002"}

    def test_only_one_sample_adopted(self, client):
        s17, s12 = self._prepare(client)
        adopted = client.post("/api/retest/adopt", json={"report": "A6", "submission": s12}).json()
        assert adopted["ok"] is True
        assert adopted["采纳样本数"] == 1
        assert adopted["已采纳瓶号"] == "BTL-S12-002"

        blocked = client.post("/api/retest/adopt", json={"report": "A6", "submission": s17}).json()
        assert blocked["ok"] is False
        assert "只能采纳一份" in blocked["message"]

        board = client.get("/api/retest/board/A6").json()
        assert board["采纳样本数"] == 1
        discarded = next(row for row in board["送检记录"] if row["送检号"] == s17)
        assert discarded["送检号"] == s17
        assert discarded["瓶号"] == "BTL-S17-002"
        assert discarded["实物状态"] == "留样待后续处置"

    def test_submit_before_unseal_blocked(self, client):
        assert _apply(client)["ok"]
        data = _submit(client, "S12", "BTL-S12-009")
        assert data["ok"] is False
        assert "封闭中" in data["message"]

    def test_duplicate_bottle_rejected(self, client):
        self._prepare(client)
        data = _submit(client, "S17", "BTL-S12-002")
        assert data["ok"] is False
        assert "瓶号" in data["message"]

    def test_sign_acceptance_requires_adoption(self, client):
        self._prepare(client)
        result = client.post("/api/restore_check/4/actions", json={"action": "签发验收"}).json()
        assert result["ok"] is False
        assert "采纳" in result["message"]


class TestIncompleteReasonAndCompletion:
    def test_incomplete_accepts_receipt_and_links_result(self, client):
        receipt = _apply(client)["回执编号"]
        sent = _submit(client, "S17", "BTL-S17-003")
        data = client.post("/api/retest/incomplete", json={
            "report": "A6",
            "receipt": receipt,
            "reason": "S12封闭，复测未完成，先在S17取得替代样本",
        }).json()
        assert data["ok"] is True
        assert data["可继续办完工"] is True
        assert data["linked_submission"]["送检号"] == sent["送检号"]
        assert data["eco_restore"]["_retest_resume"] == "可继续办完工"

        done = client.post("/api/retest/continue", json={"report": "A6"}).json()
        assert done["ok"] is True
        assert done["生态修复"]["_construction_status"] == "已办完工"

    def test_incomplete_requires_receipt(self, client):
        data = client.post("/api/retest/incomplete", json={
            "report": "A6", "receipt": "SUBR-9999", "reason": "原点封闭",
        }).json()
        assert data["ok"] is False
        assert "回执" in data["message"]


class TestTraceability:
    def test_historical_substitute_report_trace(self, client):
        data = client.get("/api/retest/trace/A5").json()["追溯"]
        assert data["使用替代样本"] is True
        assert data["原拟用点"] == "S12"
        assert data["封闭时间"] == "2026-09-28 09:00:00"
        assert data["替代采样回执"] == "SUBR-0001"
        assert data["采纳瓶号"] == "BTL-S17-001"

    def test_trace_keeps_unadopted_bottle(self, client):
        data = client.get("/api/retest/trace/A5").json()["追溯"]
        rows = {row["送检号"]: row for row in data["全部送检记录"]}
        assert rows["SEND-0002"]["采纳状态"] == "未采纳"
        assert rows["SEND-0002"]["瓶号"] == "BTL-S12-001"
        assert rows["SEND-0002"]["实物状态"] == "留样待后续处置"

    def test_current_report_trace_after_dual_submission(self, client):
        assert _apply(client)["ok"]
        client.post("/api/retest/unseal", json={"report": "A6", "point": "S12"})
        _submit(client, "S17", "BTL-S17-004")
        _submit(client, "S12", "BTL-S12-004")
        data = client.get("/api/retest/trace/A6").json()["追溯"]
        assert data["原拟用点"] == "S12"
        assert data["封闭时间"] == "2026-11-26 08:00:00"
        assert len(data["全部送检记录"]) == 2


class TestModuleCountsStable:
    def test_aux_ledgers_not_counted_as_modules(self, client):
        assert client.get("/api/health").json()["modules"] == 18
        assert client.get("/api/overview").json()["modules"].__len__() == 18
