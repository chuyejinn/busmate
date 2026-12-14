import { describe, expect, it } from 'vitest'
import { VOICE_COPY } from './constants'
import { accuracyText, dateLabel, loadSummary, parseSummaryPath, sourceText, summaryPath } from './summary'

const CARD = { studied_minutes: 8, correct: 1, answered: 2, learned: [], tomorrow: { concepts: [] } }

// fetch Response 모양만 흉내 낸다
const reply = (status, body) => ({ ok: status < 300, status, json: async () => body })

function fakeApi(routes) {
  const calls = []
  const api = async (path, options = {}) => {
    calls.push({ path, method: options.method ?? 'GET', body: options.body && JSON.parse(options.body) })
    return routes[`${options.method ?? 'GET'} ${path}`]
  }
  return { api, calls }
}

describe('정리 카드 경로', () => {
  it('끝낸 구간 번호를 붙이고 다시 읽는다', () => {
    expect(summaryPath('12', 2, 5)).toBe('/summary/12?at=2&sec=5')
    expect(parseSummaryPath('/summary/12?at=2&sec=5')).toEqual({ planId: '12', at: 2, sec: 5 })
  })
  it('끝까지 했으면(번호 없음·음수) 번호를 붙이지 않는다', () => {
    expect(summaryPath('12')).toBe('/summary/12')
    expect(summaryPath('12', -1)).toBe('/summary/12')
    expect(parseSummaryPath('/summary/12')).toEqual({ planId: '12', at: null, sec: 0 })
  })
  it('지금 구간에서 들은 초를 정수로 남긴다(DEC-076)', () => {
    expect(summaryPath('12', 0, 37.8)).toBe('/summary/12?at=0&sec=37')
    expect(parseSummaryPath('/summary/12?at=0&sec=37')).toEqual({ planId: '12', at: 0, sec: 37 })
    expect(summaryPath('12', 0, 0)).toBe('/summary/12?at=0&sec=0')
    expect(summaryPath('12', 0)).toBe('/summary/12?at=0&sec=0') // 위치를 모르면 0
    expect(summaryPath('12', 0, NaN)).toBe('/summary/12?at=0&sec=0')
  })
  it('0번 구간도 번호로 남긴다', () => {
    expect(summaryPath('3', 0, 0)).toBe('/summary/3?at=0&sec=0')
    expect(parseSummaryPath('/summary/3?at=0')).toEqual({ planId: '3', at: 0, sec: 0 }) // 예전 경로는 0초
  })
})

describe('loadSummary', () => {
  it('이미 끝낸 계획이면 GET /plans/{id}의 summary로 다시 열고 finish를 부르지 않는다', async () => {
    const { api, calls } = fakeApi({ 'GET /plans/12': reply(200, { plan_id: 12, summary: CARD }) })
    expect(await loadSummary(api, '/summary/12')).toEqual(CARD)
    expect(calls.map((c) => c.method)).toEqual(['GET'])
  })
  it('아직 끝내지 않았으면 POST /plans/{id}/finish에 끝낸 구간 번호를 보낸다', async () => {
    const { api, calls } = fakeApi({
      'GET /plans/12': reply(200, { plan_id: 12 }),
      'POST /plans/12/finish': reply(200, CARD),
    })
    expect(await loadSummary(api, '/summary/12?at=2&sec=61')).toEqual(CARD)
    expect(calls[1]).toEqual({ path: '/plans/12/finish', method: 'POST', body: { segment_index: 2, played_sec: 61 } })
  })
  it('끝까지 했으면 빈 몸체로 보낸다', async () => {
    const { api, calls } = fakeApi({
      'GET /plans/12': reply(200, { plan_id: 12 }),
      'POST /plans/12/finish': reply(200, CARD),
    })
    await loadSummary(api, '/summary/12')
    expect(calls[1].body).toEqual({})
  })
  it('실패하면 오류를 던진다', async () => {
    const { api } = fakeApi({ 'GET /plans/12': reply(404, {}) })
    await expect(loadSummary(api, '/summary/12')).rejects.toThrow()
    const second = fakeApi({ 'GET /plans/12': reply(200, {}), 'POST /plans/12/finish': reply(500, {}) })
    await expect(loadSummary(second.api, '/summary/12')).rejects.toThrow()
  })
})

describe('표시', () => {
  it('배운 것이 없으면 칸을 숨기지 않고 안내 문구를 보여 준다(DEC-076)', () => {
    expect(VOICE_COPY.summary.learnedNone).toBe('아직 끝까지 들은 구간이 없어요')
  })
  it('정답률은 맞힌 수 / 답한 수', () => {
    expect(accuracyText(CARD)).toBe('1 / 2')
    expect(accuracyText({ correct: 0, answered: 0 })).toBe('0 / 0')
  })
  it('출처 여러 개는 · 로 잇는다', () => {
    expect(sourceText(['cnn.pdf 40쪽'])).toBe('cnn.pdf 40쪽')
    expect(sourceText(['cnn.pdf 40쪽', 'cnn.pdf 21–22쪽'])).toBe('cnn.pdf 40쪽 · cnn.pdf 21–22쪽')
  })
})

describe('틀린 날짜(한국 시간)', () => {
  const now = new Date('2026-12-10T03:00:00Z') // 12월 10일 12:00 KST
  it('같은 날은 오늘, 하루 전은 어제', () => {
    expect(dateLabel('2026-12-10T01:00:00Z', now)).toBe('오늘')
    expect(dateLabel('2026-12-09T10:00:00Z', now)).toBe('어제')
  })
  it('UTC로는 전날이어도 한국 시간으로 같은 날이면 오늘', () => {
    expect(dateLabel('2026-12-09T15:30:00Z', now)).toBe('오늘') // 12월 10일 00:30 KST
  })
  it('그 전은 월·일', () => {
    expect(dateLabel('2026-12-05T01:00:00Z', now)).toBe('12월 5일')
  })
})
