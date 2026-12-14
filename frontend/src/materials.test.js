import { describe, expect, it, vi } from 'vitest'
import { VOICE_COPY } from './constants'
import { uploadPercent, uploadProgressText, watchUploadProgress } from './materials'

const C = VOICE_COPY.materials

describe('uploadProgressText — 올리는 동안 한 줄(task20)', () => {
  it('서버가 아직 쪽을 읽거나(reading) 파일을 받는 중(idle)이면 보내고 읽는 중이에요', () => {
    expect(uploadProgressText({ state: 'idle' })).toBe('파일을 보내고 쪽을 읽고 있어요')
    expect(uploadProgressText({ state: 'reading', file_name: 'a.pdf', pages_done: 0, pages_total: 0 })).toBe(
      C.progressReading,
    )
    expect(uploadProgressText(null)).toBe(C.progressReading)
  })
  it('saving이면 저장한 쪽 수 / 전체 쪽 수', () => {
    expect(uploadProgressText({ state: 'saving', file_name: 'a.pdf', pages_done: 23, pages_total: 66 })).toBe(
      '23 / 66쪽 저장했어요',
    )
  })
})

describe('uploadPercent — 막대 폭', () => {
  it('저장한 쪽 / 전체 쪽을 정수 %로', () => {
    expect(uploadPercent({ state: 'saving', pages_done: 23, pages_total: 66 })).toBe(35)
    expect(uploadPercent({ state: 'saving', pages_done: 66, pages_total: 66 })).toBe(100)
  })
  it('전체가 0쪽이거나 저장 전이면 0%', () => {
    expect(uploadPercent({ state: 'saving', pages_done: 0, pages_total: 0 })).toBe(0)
    expect(uploadPercent({ state: 'reading', pages_done: 0, pages_total: 0 })).toBe(0)
    expect(uploadPercent({ state: 'idle' })).toBe(0)
    expect(uploadPercent(null)).toBe(0)
  })
})

const res = (body) => ({ ok: true, json: () => Promise.resolve(body) })

describe('watchUploadProgress — 1초마다 GET /materials/progress', () => {
  it('멈출 때까지 되풀이해 묻고 받은 진행을 알려요', async () => {
    const replies = [
      { state: 'reading' },
      { state: 'saving', pages_done: 8, pages_total: 20 },
      { state: 'saving', pages_done: 16, pages_total: 20 },
    ]
    const api = vi.fn().mockImplementation(async () => res(replies.shift() ?? { state: 'done' }))
    const seen = []
    const stop = watchUploadProgress(api, (p) => seen.push(p), 5)
    await vi.waitFor(() => expect(seen.length).toBeGreaterThanOrEqual(3))
    stop()
    const calls = api.mock.calls.length
    expect(api.mock.calls.every(([path]) => path === '/materials/progress')).toBe(true)
    expect(seen.slice(0, 3).map((p) => p.pages_done ?? 0)).toEqual([0, 8, 16])
    await new Promise((r) => setTimeout(r, 30))
    expect(api.mock.calls.length).toBe(calls) // 멈춘 뒤에는 더 묻지 않아요
  })
  it('조회가 실패해도 업로드를 깨지 않고 다음에 다시 물어요', async () => {
    const api = vi
      .fn()
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue(res({ state: 'saving', pages_done: 1, pages_total: 2 }))
    const seen = []
    const stop = watchUploadProgress(api, (p) => seen.push(p), 5)
    await vi.waitFor(() => expect(seen).toContainEqual({ state: 'saving', pages_done: 1, pages_total: 2 }))
    stop()
  })
  it('멈춘 뒤 늦게 온 응답은 알리지 않아요', async () => {
    let resolve
    const api = vi.fn().mockReturnValue(new Promise((r) => (resolve = r)))
    const seen = []
    const stop = watchUploadProgress(api, (p) => seen.push(p), 5)
    await vi.waitFor(() => expect(api).toHaveBeenCalledTimes(1))
    stop()
    resolve(res({ state: 'saving', pages_done: 1, pages_total: 2 }))
    await new Promise((r) => setTimeout(r, 20))
    expect(seen).toEqual([])
  })
})
