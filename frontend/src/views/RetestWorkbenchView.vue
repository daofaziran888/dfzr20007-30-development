<template>
  <section class="page retest-page" data-testid="retest-page">
    <header class="page-head">
      <div>
        <h2>水质复测 · 替代采样</h2>
        <p class="page-desc">
          验收取样点无法进入时，治理队提交原点不可采说明领取替代采样回执；
          原点解封后两处可同时送检，同一项复测最终只采纳一份样本。
        </p>
      </div>
      <div class="page-actions retest-picker">
        <label>
          <span>验收报告</span>
          <select v-model="activeReport" data-testid="report-select" @change="reload">
            <option v-for="item in reports" :key="item.报告编号" :value="item.报告编号">
              {{ item.报告编号 }}（{{ item.登记编号 }}）
            </option>
          </select>
        </label>
        <button class="btn" type="button" data-testid="refresh" @click="reload">刷新</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" data-testid="error">{{ errorMessage }}</p>
    <p v-if="notice" class="notice-text" data-testid="notice">{{ notice }}</p>

    <div v-if="board" class="retest-grid">
      <article class="panel" data-testid="report-panel">
        <h3>验收报告 {{ board.验收报告 }}</h3>
        <dl class="kv">
          <dt>复测状态</dt><dd data-testid="retest-status">{{ board.复测状态 }}</dd>
          <dt>水质复测</dt><dd>{{ reportOf(board).水质复测 ?? '—' }}</dd>
          <dt>已采纳送检号</dt><dd data-testid="adopted-submission">{{ board.已采纳送检号 ?? '—' }}</dd>
          <dt>已采纳瓶号</dt><dd data-testid="adopted-bottle">{{ board.已采纳瓶号 ?? '—' }}</dd>
          <dt>采纳样本数</dt><dd data-testid="adopted-count">{{ board.采纳样本数 }}</dd>
        </dl>
        <div class="next-actions" data-testid="next-actions">
          <span class="next-label">可继续办理：</span>
          <span v-for="item in board.可继续办理" :key="item" class="chip">{{ item }}</span>
        </div>
      </article>

      <article class="panel" data-testid="original-panel">
        <h3>原拟用点</h3>
        <template v-if="board.原拟用点">
          <dl class="kv">
            <dt>点位编号</dt><dd data-testid="original-point">{{ board.原拟用点.点位编号 }}</dd>
            <dt>登记编号</dt><dd>{{ board.原拟用点.登记编号 }}</dd>
            <dt>修复河段</dt><dd>{{ board.原拟用点.修复河段 }}</dd>
            <dt>验收指标</dt><dd>{{ board.原拟用点.验收指标 }}</dd>
            <dt>封闭状态</dt><dd data-testid="original-status">{{ board.原拟用点.封闭状态 }}</dd>
            <dt>封闭时间</dt><dd data-testid="original-closed-at">{{ board.原拟用点.封闭时间 ?? '—' }}</dd>
            <dt>禁止靠岸标牌</dt><dd data-testid="original-sign">{{ board.原拟用点.标牌状态 }}</dd>
          </dl>
        </template>
        <p v-else class="empty-state">本报告未关联封闭的原拟用点。</p>
      </article>

      <article class="panel" data-testid="candidates-panel">
        <h3>替代点候选</h3>
        <table class="data-table compact">
          <thead><tr><th>点位</th><th>修复河段</th><th>验收指标</th><th>可否替代</th></tr></thead>
          <tbody>
            <tr v-for="item in board.替代点候选" :key="item.登记编号">
              <td>{{ item.点位编号 ?? item.登记编号 }}</td>
              <td>{{ item.修复河段 || '—' }}</td>
              <td>{{ item.验收指标 || '—' }}</td>
              <td :data-testid="`candidate-${item.点位编号 ?? item.登记编号}`">
                {{ item.可选 ? '可选' : '不可选' }}
              </td>
            </tr>
          </tbody>
        </table>
        <p class="hint">替代点须在同一修复责任河段内，并能代表同一验收指标。</p>
      </article>

      <article class="panel" data-testid="apply-panel">
        <h3>① 治理队申请替代复测</h3>
        <form class="retest-form" @submit.prevent="submitApply">
          <label>
            <span>原点</span>
            <input v-model="applyForm.original_point" data-testid="apply-original" />
          </label>
          <label>
            <span>替代点</span>
            <input v-model="applyForm.substitute_point" data-testid="apply-substitute" />
          </label>
          <label class="wide">
            <span>原点不可采说明</span>
            <textarea
              v-model="applyForm.inaccessibility_note"
              rows="2"
              data-testid="apply-note"
              placeholder="例：S12岸坡受损，取水位置无法进入，禁止靠岸标牌尚未撤走"
            />
          </label>
          <label>
            <span>提交角色</span>
            <select v-model="applyForm.submitted_by_role" data-testid="apply-role">
              <option value="治理队长">治理队长</option>
              <option value="检测员">检测员</option>
              <option value="环保专员">环保专员</option>
            </select>
          </label>
          <button class="btn primary" type="submit" data-testid="apply-submit" :disabled="busy">
            提交不可采说明并领取回执
          </button>
        </form>
        <p v-if="board.替代采样回执.length" class="receipt-line" data-testid="receipt-line">
          替代采样回执：{{ receiptNo }}
        </p>
      </article>

      <article class="panel" data-testid="unseal-panel">
        <h3>② 原点解封</h3>
        <p class="hint">先领替代单，再解封原点；解封不会新增可采纳样本。</p>
        <button
          class="btn"
          type="button"
          data-testid="unseal-button"
          :disabled="busy || !board.替代采样回执.length"
          @click="doUnseal"
        >
          解封 {{ board.原拟用点?.点位编号 ?? '原点' }} 并撤走禁止靠岸标牌
        </button>
      </article>

      <article class="panel wide-panel" data-testid="submissions-panel">
        <h3>③ 送检与采纳</h3>
        <form class="retest-form" @submit.prevent="submitSend">
          <label>
            <span>送检点位</span>
            <select v-model="sendForm.point" data-testid="send-point">
              <option
                v-for="item in sendablePoints"
                :key="item.登记编号"
                :value="item.点位编号 ?? item.登记编号"
              >
                {{ item.点位编号 ?? item.登记编号 }}
              </option>
            </select>
          </label>
          <label>
            <span>瓶号</span>
            <input v-model="sendForm.bottle_no" data-testid="send-bottle" placeholder="留空自动生成" />
          </label>
          <label><span>pH值</span><input v-model="sendForm.pH值" data-testid="send-ph" /></label>
          <label><span>溶解氧</span><input v-model="sendForm.溶解氧" data-testid="send-do" /></label>
          <label><span>氨氮浓度</span><input v-model="sendForm.氨氮浓度" data-testid="send-ammonia" /></label>
          <button class="btn primary" type="submit" data-testid="send-submit" :disabled="busy || !sendablePoints.length">
            提交送检请求
          </button>
        </form>

        <table class="data-table compact" data-testid="submission-table">
          <thead>
            <tr><th>送检号</th><th>瓶号</th><th>点位</th><th>来源</th><th>检测结果</th><th>采纳状态</th><th>实物状态</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in board.送检记录" :key="String(row.送检号)" :data-testid="`submission-${row.送检号}`">
              <td>{{ row.送检号 }}</td>
              <td>{{ row.瓶号 }}</td>
              <td>{{ row.点位编号 }}</td>
              <td>{{ row.来源 }}</td>
              <td>{{ row.检测结果 }}</td>
              <td>{{ row.采纳状态 }}</td>
              <td>{{ row.实物状态 }}</td>
              <td>
                <button
                  class="link"
                  type="button"
                  :data-testid="`adopt-${row.送检号}`"
                  :disabled="busy || row.采纳状态 === '已采纳'"
                  @click="doAdopt(String(row.送检号))"
                >
                  采纳此瓶
                </button>
              </td>
            </tr>
            <tr v-if="!board.送检记录.length">
              <td colspan="8" class="empty-state" data-testid="submission-empty">
                暂无送检样本。若原点仍封闭，请先申请替代复测；解封后可同时送检原点与替代点。
              </td>
            </tr>
          </tbody>
        </table>
        <p class="hint">
          同一项复测最后只有一份能供验收采纳；另一瓶仍保留送检号和瓶号，治理队可据此后处置实物。
        </p>
      </article>

      <article class="panel wide-panel" data-testid="incomplete-panel">
        <h3>④ 生态修复：受理复测未完成原因并接回结果</h3>
        <form class="retest-form" @submit.prevent="submitIncomplete">
          <label class="wide">
            <span>复测未完成原因</span>
            <input v-model="incompleteForm.reason" data-testid="incomplete-reason" />
          </label>
          <label>
            <span>替代采样回执</span>
            <input v-model="incompleteForm.receipt" data-testid="incomplete-receipt" />
          </label>
          <label>
            <span>接回送检号（可留空）</span>
            <input v-model="incompleteForm.submission" data-testid="incomplete-submission" />
          </label>
          <button class="btn" type="submit" data-testid="incomplete-submit" :disabled="busy">
            受理原因并接回结果
          </button>
          <button class="btn" type="button" data-testid="continue-submit" :disabled="busy" @click="doContinue">
            继续办完工
          </button>
        </form>
      </article>

      <article class="panel wide-panel" data-testid="trace-panel">
        <h3>下游追溯</h3>
        <dl v-if="trace" class="kv trace">
          <dt>使用替代样本</dt><dd data-testid="trace-used">{{ trace.使用替代样本 ? '是' : '否' }}</dd>
          <dt>原拟用点</dt><dd data-testid="trace-original">{{ trace.原拟用点 ?? '—' }}</dd>
          <dt>替代点</dt><dd>{{ trace.替代点 ?? '—' }}</dd>
          <dt>封闭时间</dt><dd data-testid="trace-closed-at">{{ trace.封闭时间 ?? '—' }}</dd>
          <dt>封闭原因</dt><dd>{{ trace.封闭原因 ?? '—' }}</dd>
          <dt>解封时间</dt><dd>{{ trace.解封时间 ?? '—' }}</dd>
          <dt>标牌状态</dt><dd>{{ trace.标牌状态 ?? '—' }}</dd>
          <dt>替代采样回执</dt><dd>{{ trace.替代采样回执 ?? '—' }}</dd>
          <dt>采纳送检号 / 瓶号</dt><dd>{{ trace.采纳送检号 ?? '—' }} / {{ trace.采纳瓶号 ?? '—' }}</dd>
        </dl>
        <p v-else class="empty-state">暂无追溯信息。</p>
        <table v-if="traceRecords.length" class="data-table compact">
          <thead><tr><th>送检号</th><th>瓶号</th><th>点位</th><th>来源</th><th>采纳状态</th><th>实物状态</th></tr></thead>
          <tbody>
            <tr v-for="row in traceRecords" :key="String(row.送检号)">
              <td>{{ row.送检号 }}</td><td>{{ row.瓶号 }}</td><td>{{ row.点位编号 }}</td>
              <td>{{ row.来源 }}</td><td>{{ row.采纳状态 }}</td><td>{{ row.实物状态 }}</td>
            </tr>
          </tbody>
        </table>
      </article>
    </div>

    <p v-else-if="!errorMessage" class="empty-state" data-testid="board-empty">正在读取替代复测工作台…</p>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  acceptIncompleteRetest,
  adoptSample,
  applySubstituteRetest,
  continueToCompletion,
  loadRetestBoard,
  loadRetestReports,
  submitSample,
  unsealPoint,
} from '@/api/retest-service'
import type { RetestBoard, RetestReport } from '@/api/retest-service'

type Row = Record<string, unknown>

const reports = ref<RetestReport[]>([])
const activeReport = ref('A6')
const board = ref<RetestBoard | null>(null)
const busy = ref(false)
const errorMessage = ref('')
const notice = ref('')

const applyForm = reactive({
  original_point: 'S12',
  substitute_point: 'S17',
  inaccessibility_note: '',
  submitted_by_role: '治理队长',
  submitted_by: '沈二十',
})
const sendForm = reactive({
  point: 'S17',
  bottle_no: '',
  pH值: '7.1',
  溶解氧: '6.6',
  氨氮浓度: '0.31',
})
const incompleteForm = reactive({ reason: '原点S12封闭，取样位置无法进入，复测未完成', receipt: '', submission: '' })

const receiptNo = computed(() => {
  const first = board.value?.替代采样回执?.[0] as Row | undefined
  return first ? String(first.回执编号 ?? first.替代采样回执 ?? '') : ''
})

function reportOf(value: RetestBoard): Row {
  return value.report
}

const trace = computed<Row | null>(() => {
  const value = board.value?.下游追溯
  return value && Object.keys(value).length ? (value as Row) : null
})

const traceRecords = computed<Row[]>(() => (trace.value?.全部送检记录 as Row[] | undefined) ?? [])

const sendablePoints = computed(() => {
  if (!board.value) return []
  const points: { 点位编号: string | null; 登记编号: string }[] = []
  if (board.value.原拟用点) {
    points.push({
      点位编号: board.value.原拟用点.点位编号,
      登记编号: board.value.原拟用点.登记编号,
    })
  }
  for (const item of board.value.替代采样回执) {
    points.push({ 点位编号: String(item.替代点), 登记编号: String(item.替代点登记编号) })
  }
  return points.filter((item) => item.点位编号)
})

async function run(action: () => Promise<{ ok: boolean; message: string }>) {
  busy.value = true
  errorMessage.value = ''
  notice.value = ''
  try {
    const result = await action()
    if (!result.ok) throw new Error(result.message)
    notice.value = result.message
    await loadBoard()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  } finally {
    busy.value = false
  }
}

async function loadBoard() {
  board.value = await loadRetestBoard(activeReport.value)
  if (board.value.原拟用点) {
    applyForm.original_point = board.value.原拟用点.点位编号 ?? 'S12'
  }
  const optional = board.value.替代点候选.find((item) => item.可选)
  if (optional?.点位编号) applyForm.substitute_point = optional.点位编号
  const receipts = board.value.替代采样回执
  if (receipts.length) {
    const row = receipts[0] as Row
    incompleteForm.receipt = String(row.回执编号 ?? '')
    applyForm.substitute_point = String(row.替代点 ?? applyForm.substitute_point)
  }
  const sendable = sendablePoints.value
  if (sendable.length) sendForm.point = sendable[sendable.length - 1].点位编号 ?? 'S17'
}

async function reload() {
  errorMessage.value = ''
  notice.value = ''
  try {
    reports.value = await loadRetestReports()
    if (!reports.value.some((item) => item.报告编号 === activeReport.value)) {
      activeReport.value = reports.value.find((item) => item.使用替代样本)?.报告编号
        ?? reports.value[0]?.报告编号
        ?? 'A6'
    }
    await loadBoard()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '工作台读取失败'
  }
}

function submitApply() {
  return run(() => applySubstituteRetest({ ...applyForm, report: activeReport.value }))
}

function doUnseal() {
  return run(() => unsealPoint({ report: activeReport.value, point: applyForm.original_point }))
}

function submitSend() {
  const result = {
    pH值: sendForm.pH值,
    溶解氧: sendForm.溶解氧,
    氨氮浓度: sendForm.氨氮浓度,
  }
  return run(() =>
    submitSample({
      report: activeReport.value,
      point: sendForm.point,
      bottle_no: sendForm.bottle_no,
      result,
      submitted_by: '沈二十',
    }),
  )
}

function doAdopt(submission: string) {
  return run(() => adoptSample({ report: activeReport.value, submission }))
}

function submitIncomplete() {
  return run(() =>
    acceptIncompleteRetest({
      report: activeReport.value,
      receipt: incompleteForm.receipt,
      reason: incompleteForm.reason,
      submission: incompleteForm.submission,
    }),
  )
}

function doContinue() {
  return run(() => continueToCompletion({ report: activeReport.value }))
}

onMounted(reload)
</script>

<style scoped>
.retest-picker { display: flex; align-items: flex-end; gap: 10px; }
.retest-picker label span { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.retest-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px; }
.panel h3 { margin: 0 0 10px; font-size: 14px; }
.wide-panel { grid-column: 1 / -1; }
.kv { display: grid; grid-template-columns: 120px 1fr; gap: 4px 10px; margin: 0; }
.kv dt { color: var(--muted); font-size: 12px; }
.kv dd { margin: 0; font-size: 13px; word-break: break-all; }
.trace { grid-template-columns: 140px 1fr; }
.compact th, .compact td { padding: 6px 8px; font-size: 12px; }
.next-actions { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.next-label { font-size: 12px; color: var(--muted); }
.chip { background: #eef4ff; color: #1f4fa8; border-radius: 10px; padding: 2px 8px; font-size: 12px; }
.retest-form { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-bottom: 8px; }
.retest-form label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.retest-form label.wide { flex: 1 1 320px; }
.retest-form input, .retest-form select, .retest-form textarea {
  padding: 6px 10px; border: 1px solid var(--border); border-radius: 6px; font-size: 13px; font-family: inherit;
}
.hint { color: var(--muted); font-size: 12px; margin: 6px 0 0; }
.notice-text { color: #1f7a3d; font-size: 13px; }
.receipt-line { font-size: 13px; color: #1f4fa8; margin: 8px 0 0; }
</style>
