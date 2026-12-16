import { describe, expect, it } from 'vitest'
import { VOICE_COPY } from './constants'
import {
  saveHeardAll,
  clearPosition,
  formatTime,
  mediaInfo,
  nextLabel,
  nextPlayable,
  nextRate,
  readPosition,
  readRate,
  replayTime,
  savePosition,
  saveRate,
} from './player'

// localStorage 대신 쓰는 메모리 저장소
function memory() {
  const m = new Map()
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }
}

const C = VOICE_COPY.listen
const SEGMENTS = [
  { kind: 'listen', title: 'CNN 풀링층' },
  { kind: 'listen', title: 'CNN 풀링층' },
  { kind: 'quiz', title: '퀴즈' },
  { kind: 'summary', title: '정리' },
]

describe('재생 속도', () => {
  it('0.85 → 1.0 → 1.2 → 1.5 → 0.85로 순환해요', () => {
    expect([0.85, 1, 1.2, 1.5].map(nextRate)).toEqual([1, 1.2, 1.5, 0.85])
  })
  it('마지막 값을 기억하고, 없거나 이상한 값이면 1.0배예요', () => {
    const s = memory()
    expect(readRate(s)).toBe(1)
    saveRate(s, 1.5)
    expect(readRate(s)).toBe(1.5)
    s.setItem('playbackRate', '3')
    expect(readRate(s)).toBe(1)
  })
  it('버튼 글자', () => {
    expect([0.85, 1, 1.2, 1.5].map(C.rate)).toEqual(['0.85x', '1.0x', '1.2x', '1.5x'])
  })
})

describe('다시', () => {
  it('약 10초 뒤로, 0초 아래로는 가지 않아요', () => {
    expect(replayTime(87)).toBe(77)
    expect(replayTime(4)).toBe(0)
  })
})

describe('재생 위치 저장·복원', () => {
  it('저장한 구간·위치에서 이어 들어요', () => {
    const s = memory()
    savePosition(s, 7, 1, 42.5)
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 1, time: 42.5 })
    expect(readPosition(s, 8, SEGMENTS)).toEqual({ index: 0, time: 0 }) // 다른 계획은 처음부터
  })
  it('저장값이 없거나 깨졌거나 들을 구간이 아니면 첫 들을 구간부터', () => {
    const s = memory()
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 0, time: 0 })
    s.setItem('listen:7', '{깨짐')
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 0, time: 0 })
    savePosition(s, 7, 2, 10) // 퀴즈 구간
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 0, time: 0 })
    savePosition(s, 7, 9, 10) // 없는 구간
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 0, time: 0 })
  })
  it('계획이 끝나면 지워요', () => {
    const s = memory()
    savePosition(s, 7, 3, 5)
    clearPosition(s, 7)
    expect(readPosition(s, 7, SEGMENTS)).toEqual({ index: 0, time: 0 })
  })
})

describe('구간 이동과 표시', () => {
  it('다음 들을 구간은 퀴즈를 건너뛰어요', () => {
    expect(nextPlayable(SEGMENTS, 0)).toBe(1)
    expect(nextPlayable(SEGMENTS, 1)).toBe(3)
    expect(nextPlayable(SEGMENTS, 3)).toBe(-1)
  })
  it('다음 할 것', () => {
    expect(nextLabel(SEGMENTS, 1, C)).toBe('퀴즈')
    expect(nextLabel(SEGMENTS, 2, C)).toBe('정리')
    expect(nextLabel(SEGMENTS, 3, C)).toBeNull()
  })
  it('잠금화면 정보는 "제목 n/전체", "다음: 퀴즈"', () => {
    expect(mediaInfo(SEGMENTS, 1, C)).toEqual({ title: 'CNN 풀링층 2/4', artist: '다음: 퀴즈' })
    expect(mediaInfo(SEGMENTS, 3, C)).toEqual({ title: '정리 4/4', artist: '' })
  })
  it('시간 표시', () => {
    expect(formatTime(87.9)).toBe('1:27')
    expect(formatTime(NaN)).toBe('0:00')
  })
})

describe('saveHeardAll (DEC-100)', () => {
  it('끝까지 들은 것을 기억해서 다시 열어도 처음부터 읽지 않는다', () => {
    const store = new Map()
    const storage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) }
    const segments = [{ kind: 'listen' }, { kind: 'summary' }]
    saveHeardAll(storage, '7', segments)
    expect(readPosition(storage, '7', segments)).toEqual({ index: -1, time: 0 })
  })
})
