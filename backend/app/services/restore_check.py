"""修复验收领域服务：签发前校验同一项复测只能采纳一份样本。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RestoreCheckService(BaseModuleService):
    MODULE = "restore_check"
    ENTITY = "验收报告"
    OPERATION_TERM = "签发验收"
    LIST_FIELDS = ["报告编号", "验收日期", "水质复测", "植被覆盖率", "生态评分", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["验收日期", "水质复测", "植被覆盖率"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"签发验收": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []

    def run_action(self, entry_id: int, action: str):
        if action == "签发验收":
            from app.services import substitute_retest as retest

            entry = self.get_entry(entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            gate = retest.acceptance_gate(entry)
            if not gate["ok"]:
                return None, gate["message"]
        return super().run_action(entry_id, action)
