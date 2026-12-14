import { describe, expect, it, vi } from 'vitest'
import { VOICE_COPY } from './constants'
import { prefetchNote, prefetchPlan, reusedPlanPath, watchPrefetch } from './prefetch'

describe('prefetchPlan — 홈 진입 때 미리 만들기', () => {
  it('POST /plans/prefetch에 컨디션만 보내요(노선은 아직 없음)', async () => {
    const api = vi.fn().mockResolvedValue({ ok: true })
    await prefetchPlan(api, 'normal')
    expect(api).toHaveBeenCalledTimes(1)
    const [path, options] = api.mock.calls[0]
    expect(path).toBe('/plans/prefetch')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ condition: 'normal' })
  })
  it('네트워크가 실패해도 홈을 깨지 않아요', async () => {
    const api = vi.fn().mockRejectedValue(new Error('offline'))
    await expect(prefetchPlan(api, 'normal')).resolves.toBeNull()
  })
})

describe('reusedPlanPath — 미리 만든 계획이면 바로 계획 확인', () => {
  it('단계 없이 온 plan_id는 계획 확인 화면으로 가요', () => {
    expect(reusedPlanPath({ plan_id: 7 }, 0)).toBe('/plan/7')
  })
  it('단계를 거쳐 만든 계획은 "계획 보기"를 기다려요', () => {
    expect(reusedPlanPath({ plan_id: 7 }, 5)).toBeNull()
  })
  it('단계·오류 이벤트는 이동하지 않아요', () => {
    expect(reusedPlanPath({ step: 1, text: 'a', detail: '' }, 0)).toBeNull()
    expect(reusedPlanPath({ error: 'generation_failed', text: 'x' }, 0)).toBeNull()
  })
})

const res = (body) => ({ ok: true, json: () => Promise.resolve(body) })
const NONE = { plan_id: null, ready: false, building: false }
const BUILDING = { plan_id: null, ready: false, building: true }

describe('prefetchNote — 홈에 미리 만들기 상태를 작게(DEC-083)', () => {
  it('만드는 중이면 "만들고 있어요", 다 되면 "준비됐어요"', () => {
    expect(prefetchNote(BUILDING, 'normal', 'normal')).toBe(VOICE_COPY.home.prefetchBuilding)
    expect(prefetchNote({ plan_id: 3, ready: true }, 'normal', 'normal')).toBe(VOICE_COPY.home.prefetchReady)
  })
  it('상태를 모르거나 만들지 않으면 아무것도 보이지 않아요', () => {
    expect(prefetchNote(null, 'normal', 'normal')).toBeNull()
    expect(prefetchNote(NONE, 'normal', 'normal')).toBeNull()
  })
  it('컨디션을 바꾸면 출발 때 새로 만드니 보이지 않아요', () => {
    expect(prefetchNote({ plan_id: 3, ready: true }, 'tired', 'normal')).toBeNull()
  })
})

describe('watchPrefetch — 시작하고, 만드는 중이면 가볍게 다시 물어요', () => {
  it('POST가 ready면 그대로 알리고 다시 묻지 않아요', async () => {
    const api = vi.fn().mockResolvedValue(res({ plan_id: 5, ready: true }))
    const seen = []
    watchPrefetch(api, 'normal', (s) => seen.push(s), 10)
    await vi.waitFor(() => expect(seen).toEqual([{ plan_id: 5, ready: true }]))
    expect(api).toHaveBeenCalledTimes(1)
    expect(api.mock.calls[0][0]).toBe('/plans/prefetch')
  })
  it('만드는 중이면 GET /plans/prefetch로 다시 물어 준비될 때까지 따라가요', async () => {
    const api = vi
      .fn()
      .mockResolvedValueOnce(res({ plan_id: null, ready: false }))
      .mockResolvedValueOnce(res(BUILDING))
      .mockResolvedValueOnce(res(BUILDING))
      .mockResolvedValueOnce(res({ plan_id: 9, ready: true, building: false }))
    const seen = []
    watchPrefetch(api, 'normal', (s) => seen.push(s), 5)
    await vi.waitFor(() => expect(seen.at(-1)).toEqual({ plan_id: 9, ready: true, building: false }))
    expect(seen).toEqual([BUILDING, BUILDING, { plan_id: 9, ready: true, building: false }])
    expect(api.mock.calls.slice(1).map((c) => c[0])).toEqual(Array(3).fill('/plans/prefetch?condition=normal'))
    expect(api.mock.calls[1][1]).toBeUndefined() // 재조회는 GET(새로 만들지 않음)
    await new Promise((r) => setTimeout(r, 30))
    expect(api).toHaveBeenCalledTimes(4) // 준비되면 멈춰요
  })
  it('만들지 않으면(첫 사용·하루 4번) 한 번만 물어요', async () => {
    const api = vi.fn().mockResolvedValueOnce(res({ plan_id: null, ready: false })).mockResolvedValue(res(NONE))
    const seen = []
    watchPrefetch(api, 'normal', (s) => seen.push(s), 5)
    await vi.waitFor(() => expect(seen).toEqual([NONE]))
    await new Promise((r) => setTimeout(r, 30))
    expect(api).toHaveBeenCalledTimes(2)
  })
  it('홈을 떠나면(stop) 더 묻지도 알리지도 않아요', async () => {
    const api = vi.fn().mockResolvedValueOnce(res({ plan_id: null, ready: false })).mockResolvedValue(res(BUILDING))
    const seen = []
    const stop = watchPrefetch(api, 'normal', (s) => seen.push(s), 60)
    await vi.waitFor(() => expect(seen.length).toBe(1), { interval: 5 })
    stop()
    await new Promise((r) => setTimeout(r, 120))
    expect(api).toHaveBeenCalledTimes(2)
    expect(seen.length).toBe(1)
  })
  it('네트워크가 실패해도 홈을 깨지 않아요', async () => {
    const api = vi.fn().mockRejectedValue(new Error('offline'))
    const seen = []
    watchPrefetch(api, 'normal', (s) => seen.push(s), 5)
    await vi.waitFor(() => expect(seen).toEqual([null]))
  })
})
