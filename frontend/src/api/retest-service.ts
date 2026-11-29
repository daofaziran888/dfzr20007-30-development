/** 替代复测接口封装：工作台、申请回执、解封、送检、采纳与追溯。 */
import { request } from './client'

export type RetestBoard = {
  ok: boolean
  message: string
  report: Record<string, unknown>
  验收报告: string
  复测状态: string
  原拟用点: {
    点位编号: string | null
    登记编号: string
    修复河段: string
    验收指标: string
    封闭状态: string
    封闭时间: string | null
    标牌状态: string
  } | null
  替代点候选: {
    点位编号: string | null
    登记编号: string
    修复河段: string
    验收指标: string
    状态: string
    可选: boolean
  }[]
  替代申请: Record<string, unknown>[]
  替代采样回执: Record<string, unknown>[]
  送检记录: Record<string, unknown>[]
  已采纳送检号: string | null
  已采纳瓶号: string | null
  采纳样本数: number
  可继续办理: string[]
  下游追溯: Record<string, unknown>
}

export type RetestReport = {
  报告编号: string
  登记编号: string
  验收日期: string
  状态: string
  水质复测: string
  复测状态: string
  原拟用点: string | null
  替代点: string | null
  采纳瓶号: string | null
  使用替代样本: boolean
}

export type RetestAction = {
  ok: boolean
  message: string
  [key: string]: unknown
}

async function postJson<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body) })
  if (!response.ok) throw new Error(`接口返回 ${response.status}，数据未更新`)
  return (await response.json()) as T
}

export async function loadRetestReports(): Promise<RetestReport[]> {
  const response = await request('/api/retest/reports')
  if (!response.ok) throw new Error('验收报告读取失败')
  const payload = (await response.json()) as { items: RetestReport[] }
  return payload.items
}

export async function loadRetestBoard(report: string): Promise<RetestBoard> {
  const response = await request(`/api/retest/board/${encodeURIComponent(report)}`)
  if (!response.ok) throw new Error('替代复测工作台读取失败')
  return (await response.json()) as RetestBoard
}

export function applySubstituteRetest(body: {
  report: string
  original_point: string
  substitute_point: string
  inaccessibility_note: string
  submitted_by_role: string
  submitted_by?: string
}): Promise<RetestAction> {
  return postJson('/api/retest/apply', body)
}

export function unsealPoint(body: { report: string; point: string; note?: string }): Promise<RetestAction> {
  return postJson('/api/retest/unseal', body)
}

export function submitSample(body: {
  report: string
  point: string
  bottle_no?: string
  sampled_at?: string
  result?: Record<string, string>
  submitted_by?: string
}): Promise<RetestAction> {
  return postJson('/api/retest/submit', body)
}

export function adoptSample(body: { report: string; submission: string }): Promise<RetestAction> {
  return postJson('/api/retest/adopt', body)
}

export function acceptIncompleteRetest(body: {
  report: string
  receipt: string
  reason: string
  submission?: string
}): Promise<RetestAction> {
  return postJson('/api/retest/incomplete', body)
}

export function continueToCompletion(body: { report: string }): Promise<RetestAction> {
  return postJson('/api/retest/continue', body)
}
