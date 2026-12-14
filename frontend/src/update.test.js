import { describe, expect, it } from 'vitest'
import { formatBuild, isSafeScreen, markUpdated, shouldReload, takeUpdated } from './update'

describe('isSafeScreen — 진행 중인 활동이 없는 화면', () => {
  it('홈과 로그인 화면은 안전해요', () => {
    expect(isSafeScreen('/', true)).toBe(true)
    expect(isSafeScreen('/trip/abc', false)).toBe(true) // 로그인 안 됨 = 로그인 화면
  })
  it('듣기·퀴즈·계획 만드는 중은 안전하지 않아요', () => {
    expect(isSafeScreen('/trip/abc', true)).toBe(false)
    expect(isSafeScreen('/trip/abc/quiz', true)).toBe(false)
    expect(isSafeScreen('/plan/making', true)).toBe(false)
  })
})

describe('shouldReload — 새 버전을 지금 적용할지', () => {
  it('새 버전이 없으면 새로고침하지 않아요', () => {
    expect(shouldReload({ pending: false, path: '/', loggedIn: true })).toBe(false)
  })
  it('새 버전이 있고 홈이면 새로고침해요', () => {
    expect(shouldReload({ pending: true, path: '/', loggedIn: true })).toBe(true)
  })
  it('새 버전이 있어도 듣기·퀴즈 중이면 기다려요', () => {
    expect(shouldReload({ pending: true, path: '/trip/abc', loggedIn: true })).toBe(false)
    expect(shouldReload({ pending: true, path: '/trip/abc/quiz', loggedIn: true })).toBe(false)
  })
  it('듣기 화면을 떠나 홈으로 가면 그때 새로고침해요', () => {
    const state = { pending: true, path: '/trip/abc/quiz', loggedIn: true }
    expect(shouldReload(state)).toBe(false)
    expect(shouldReload({ ...state, path: '/' })).toBe(true)
  })
})

describe('formatBuild — 버전 표시(DEC-077)', () => {
  it('UTC 빌드 시각을 한국 시각 월/일 시:분으로', () => {
    expect(formatBuild('2026-12-10T02:29:00.000Z')).toBe('12/10 11:29')
  })
  it('한국 날짜가 다음 날로 넘어가는 경우', () => {
    expect(formatBuild('2026-12-09T15:05:00.000Z')).toBe('12/10 00:05')
  })
  it('값이 없거나 잘못되면 빈 글', () => {
    expect(formatBuild(undefined)).toBe('')
    expect(formatBuild('abc')).toBe('')
  })
})

describe('markUpdated·takeUpdated — 새 버전 알림은 한 번만', () => {
  const memory = () => {
    const m = new Map()
    return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) }
  }
  it('표시가 없으면 false', () => {
    expect(takeUpdated(memory())).toBe(false)
  })
  it('표시하면 한 번 true, 그다음은 false', () => {
    const s = memory()
    markUpdated(s)
    expect(takeUpdated(s)).toBe(true)
    expect(takeUpdated(s)).toBe(false)
  })
})
