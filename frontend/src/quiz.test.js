import { describe, expect, it } from 'vitest'
import {
  EAR_SIDES,
  HINT_LIMIT,
  canAnswer,
  leftQuizIds,
  correctAnswer,
  grade,
  markedRight,
  nextStop,
  quizStart,
  quizStep,
  readQuizAt,
  saveQuizAt,
  showHint,
  quietWav,
  spokenText,
  countHint,
} from './quiz'

function memory() {
  const m = new Map()
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }
}

const OX = {
  concept: '풀링층 가중치',
  ear: { type: 'ox', question: '풀링층에는 학습하는 가중치가 있다', answer: 'X' },
  eye: { question: '2×2 맥스 풀링 뒤 크기는?', choices: ['반으로', '그대로', '두 배', '채널 반'], answer: 0 },
  explanation: '풀링은 고르기만 해요.',
}
const TWO = {
  concept: '맥스 풀링',
  ear: { type: 'two', question: '가장 큰 값을 고르는 풀링은?', choices: ['맥스 풀링', '평균 풀링'], answer: '맥스 풀링' },
  eye: OX.eye,
  explanation: '맥스 풀링은 큰 값을 골라요.',
}
const SEGMENTS = [
  { kind: 'listen' },
  { kind: 'quiz', quiz_ids: [0, 1] },
  { kind: 'quiz', quiz_ids: [2] },
  { kind: 'listen' },
  { kind: 'quiz', quiz_ids: [3] },
  { kind: 'summary' },
]

describe('채점(서버와 같은 규칙)', () => {
  it('O/X는 왼쪽 = O, 오른쪽 = X', () => {
    expect(grade(OX, 'ear', 'X')).toBe(true)
    expect(grade(OX, 'ear', 'O')).toBe(false)
    expect(correctAnswer(OX, 'ear')).toBe('X')
  })
  it('2지선다는 1번 = O 자리, 2번 = X 자리', () => {
    expect(correctAnswer(TWO, 'ear')).toBe('O')
    expect(grade(TWO, 'ear', 'O')).toBe(true)
    expect(grade(TWO, 'ear', 'X')).toBe(false)
  })
  it('눈 모드는 보기 번호', () => {
    expect(grade(OX, 'eye', 0)).toBe(true)
    expect(grade(OX, 'eye', 2)).toBe(false)
    expect(correctAnswer(OX, 'eye')).toBe(0)
  })
})

describe('소리로 읽을 글(서버 mp3와 같은 글)', () => {
  it('O/X는 문제만, 2지선다·눈 모드는 보기 번호까지', () => {
    expect(spokenText(OX, 'ear')).toBe('풀링층에는 학습하는 가중치가 있다')
    expect(spokenText(TWO, 'ear')).toBe('가장 큰 값을 고르는 풀링은? 1번, 맥스 풀링. 2번, 평균 풀링.')
    expect(spokenText(OX, 'eye')).toBe('2×2 맥스 풀링 뒤 크기는? 1번, 반으로. 2번, 그대로. 3번, 두 배. 4번, 채널 반.')
  })
})

describe('문제 하나의 흐름', () => {
  const run = (...events) => events.reduce(quizStep, quizStart())
  it('읽기 → 대기 → 답', () => {
    expect(run().phase).toBe('ask')
    expect(run('asked').phase).toBe('wait')
    expect(run('asked', 'answer').phase).toBe('answered')
  })
  it('읽는 중에도 답할 수 있다', () => {
    expect(run('answer').phase).toBe('answered')
  })
  it('무응답이면 한 번 더 읽고, 또 없으면 건너뜀', () => {
    const again = run('asked', 'timeout')
    expect(again.phase).toBe('ask')
    expect(again.reads).toBe(2)
    expect(run('asked', 'timeout', 'asked', 'timeout').phase).toBe('skipped')
  })
  it('길게 누르면 다시 읽고, 다시 묻기 횟수는 그대로', () => {
    const s = run('asked', 'timeout', 'asked', 'replay')
    expect(s.phase).toBe('ask')
    expect(s.tries).toBe(1)
    expect(s.reads).toBe(3)
  })
  it('외부 끊김: 타이머가 멈추고 끊긴 동안 답·시간 초과를 받지 않는다', () => {
    const paused = run('asked', 'interrupt')
    expect(paused.phase).toBe('paused')
    expect(canAnswer(paused)).toBe(false)
    expect(quizStep(paused, 'answer')).toEqual(paused)
    expect(quizStep(paused, 'timeout')).toEqual(paused)
    expect(quizStep(paused, 'replay')).toEqual(paused)
  })
  it('끊김이 끝나면 그 문제를 처음부터 다시 읽고, 건너뜀으로 세지 않는다', () => {
    const s = run('asked', 'timeout', 'asked', 'interrupt', 'resume')
    expect(s.phase).toBe('ask')
    expect(s.tries).toBe(0)
    expect(run('asked', 'timeout', 'asked', 'interrupt', 'resume', 'asked', 'timeout').phase).toBe('ask')
  })
  it('해설·건너뜀 중 끊긴 채 다음 문제가 열리면 끊김 상태로 시작해, 답·시간 초과(건너뜀)를 받지 않는다', () => {
    const held = quizStart(true)
    expect(held.phase).toBe('paused')
    expect(quizStep(held, 'timeout')).toEqual(held)
    expect(quizStep(held, 'answer')).toEqual(held)
    const back = quizStep(held, 'resume')
    expect(back.phase).toBe('ask')
    expect(back.tries).toBe(0)
    expect(back.reads).toBe(2) // 다시 읽기를 새로 시작하게 바뀐다
    expect(quizStart().phase).toBe('ask')
  })
  it('답한 뒤에는 다른 이벤트가 바꾸지 않는다', () => {
    const done = run('answer')
    for (const e of ['asked', 'timeout', 'answer', 'interrupt', 'resume', 'replay']) expect(quizStep(done, e)).toEqual(done)
  })
})

describe('듣기 ↔ 퀴즈 연결', () => {
  it('다음 구간이 퀴즈면 퀴즈, 아니면 다음 들을 구간', () => {
    expect(nextStop(SEGMENTS, 0)).toEqual({ quiz: 1 })
    expect(nextStop(SEGMENTS, 3)).toEqual({ quiz: 4 })
    expect(nextStop([{ kind: 'listen' }, { kind: 'summary' }], 0)).toEqual({ listen: 1 })
    expect(nextStop(SEGMENTS, 5)).toEqual({ done: true })
  })
  it('퀴즈 뒤에는 이어지는 퀴즈 구간, 아니면 다음 들을 구간', () => {
    expect(nextStop(SEGMENTS, 1)).toEqual({ quiz: 2 })
    expect(nextStop(SEGMENTS, 2)).toEqual({ listen: 3 })
    expect(nextStop([{ kind: 'listen' }, { kind: 'quiz' }], 1)).toEqual({ done: true })
  })
  it('퀴즈 위치를 기억하고, 없거나 맞지 않으면 첫 퀴즈 구간의 처음', () => {
    const st = memory()
    expect(readQuizAt(st, 7, SEGMENTS)).toEqual({ seg: 1, n: 0 })
    saveQuizAt(st, 7, 2, 0)
    expect(readQuizAt(st, 7, SEGMENTS)).toEqual({ seg: 2, n: 0 })
    saveQuizAt(st, 7, 0, 1)
    expect(readQuizAt(st, 7, SEGMENTS)).toEqual({ seg: 1, n: 0 })
    st.setItem('quiz:7', 'broken')
    expect(readQuizAt(st, 7, SEGMENTS)).toEqual({ seg: 1, n: 0 })
  })
})

describe('답 안내는 처음 퀴즈 3번까지만', () => {
  it('세 문제 동안 보이고 그 뒤로는 안 보인다', () => {
    const st = memory()
    const shown = []
    for (let i = 0; i < 5; i++) {
      shown.push(showHint(st))
      countHint(st)
    }
    expect(HINT_LIMIT).toBe(3)
    expect(shown).toEqual([true, true, true, false, false])
  })
})

describe('퀴즈 화면 배경음(잠금화면 유지, DEC-079)', () => {
  const view = (wav) => new DataView(wav.buffer)
  it('iOS가 재생하는 표준 WAV: 44.1kHz 모노 16비트 PCM', () => {
    const wav = quietWav(1)
    const v = view(wav)
    expect(String.fromCharCode(...wav.slice(0, 4))).toBe('RIFF')
    expect(String.fromCharCode(...wav.slice(8, 12))).toBe('WAVE')
    expect(v.getUint16(20, true)).toBe(1) // PCM
    expect(v.getUint16(22, true)).toBe(1) // 모노
    expect(v.getUint32(24, true)).toBe(44100)
    expect(v.getUint32(28, true)).toBe(44100 * 2)
    expect(v.getUint16(34, true)).toBe(16)
    expect(wav.length).toBe(44 + 44100 * 2)
    expect(v.getUint32(40, true)).toBe(44100 * 2)
  })
  it('기본 길이는 30초 이상(짧은 소리를 갈아 끼우지 않는다)', () => {
    const v = view(quietWav())
    expect(v.getUint32(40, true) / (44100 * 2)).toBeGreaterThanOrEqual(30)
  })
  it('완전한 무음이 아니라 들리지 않을 만큼 아주 작은 소리(±4 이하)', () => {
    const wav = quietWav(1)
    const v = view(wav)
    const samples = Array.from({ length: 44100 }, (_, i) => v.getInt16(44 + i * 2, true))
    expect(samples.some((x) => x !== 0)).toBe(true)
    expect(Math.max(...samples.map(Math.abs))).toBeLessThanOrEqual(4)
  })
})

describe('정답 칸 "정답" 표시(SPEC 6.3, DESIGN 4·5)', () => {
  const marked = (item, mode, values, answered) => values.filter((v) => markedRight(answered, v, correctAnswer(item, mode)))
  it('귀 2지선다에서 오른쪽(2번)을 틀리면 왼쪽(1번) 반에 표시한다', () => {
    expect(marked(TWO, 'ear', EAR_SIDES, true)).toEqual(['O'])
  })
  it('귀 O/X 정답 자리에 표시한다', () => {
    expect(marked(OX, 'ear', EAR_SIDES, true)).toEqual(['X'])
  })
  it('눈 모드는 정답 보기 번호 칸에 표시한다', () => {
    expect(marked(OX, 'eye', [0, 1, 2, 3], true)).toEqual([0])
  })
  it('답하기 전에는 어디에도 표시하지 않는다', () => {
    expect(marked(TWO, 'ear', EAR_SIDES, false)).toEqual([])
  })
})

describe('leftQuizIds (DEC-101)', () => {
  const plan = {
    segments: [{ kind: 'listen' }, { kind: 'quiz', quiz_ids: [0, 1] }, { kind: 'listen' }, { kind: 'quiz', quiz_ids: [2] }],
    unanswered: [1, 2],
  }
  it('지나온 퀴즈 구간에서 안 푼 문제만 고른다', () => {
    expect(leftQuizIds(plan, 2)).toEqual([1])
    expect(leftQuizIds(plan, 0)).toEqual([])
  })
  it('끝까지 들었으면 안 푼 문제 모두', () => {
    expect(leftQuizIds(plan, -1)).toEqual([1, 2])
  })
})
