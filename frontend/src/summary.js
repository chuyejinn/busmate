// 정리 카드(화면 10)·오답 노트(화면 8)의 순수 로직. 화면 없이 vitest로 테스트한다.
import { VOICE_COPY } from './constants'

const DAY_MS = 24 * 60 * 60 * 1000
const KST_MS = 9 * 60 * 60 * 1000

// 끝낼 때 있던 구간 번호(at)와 그 구간에서 들은 초(sec, 정수)를 경로에 남긴다(DEC-076). 끝까지 했으면 둘 다 없이
export const summaryPath = (planId, at, sec) =>
  `/summary/${planId}${at >= 0 ? `?at=${at}&sec=${Math.floor(sec) || 0}` : ''}`

export function parseSummaryPath(path) {
  const [base, query = ''] = path.split('?')
  const params = new URLSearchParams(query)
  const at = params.get('at')
  return { planId: base.split('/')[2], at: at === null ? null : Number(at), sec: Number(params.get('sec')) || 0 }
}

const json = (res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status))))

// 끝낸 계획은 GET /plans/{id}의 summary로 다시 열고, 아니면 POST /plans/{id}/finish로 만든다(SPEC 7)
export async function loadSummary(api, path) {
  const { planId, at, sec } = parseSummaryPath(path)
  const plan = await api(`/plans/${planId}`).then(json)
  if (plan.summary) return plan.summary
  const body = at === null ? {} : { segment_index: at, played_sec: sec }
  return api(`/plans/${planId}/finish`, { method: 'POST', body: JSON.stringify(body) }).then(json)
}

export const accuracyText = (card) => `${card.correct} / ${card.answered}`

export const sourceText = (pages) => pages.join(' · ')

// 한국 시간 날짜 번호(일 단위)
const kstDay = (date) => Math.floor((date.getTime() + KST_MS) / DAY_MS)

// 오답 노트 틀린 날짜: 오늘 / 어제 / 12월 5일
export function dateLabel(iso, now = new Date()) {
  const at = new Date(iso)
  const diff = kstDay(now) - kstDay(at)
  if (diff === 0) return VOICE_COPY.wrong.today
  if (diff === 1) return VOICE_COPY.wrong.yesterday
  const kst = new Date(at.getTime() + KST_MS)
  return VOICE_COPY.wrong.date(kst.getUTCMonth() + 1, kst.getUTCDate())
}
