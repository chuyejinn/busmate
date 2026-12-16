// 퀴즈 화면(4, 5)의 순수 로직. 화면·오디오 없이 vitest로 테스트한다(DEC-052).
import { PLAYABLE, readPosition } from './player'

export const EAR_SIDES = ['O', 'X'] // 왼쪽 = O(2지선다 1번), 오른쪽 = X(2번)(SPEC 6.1)
export const HINT_LIMIT = 3 // 답하는 방법 안내는 처음 퀴즈 3번까지만(SPEC 6.3)
const HINT_KEY = 'quizHints'
const quizKey = (planId) => `quiz:${planId}`

// 정답을 답과 같은 형식으로: 귀는 'O'/'X'(자리), 눈은 보기 번호(0~3). 서버 quiz.py와 같은 규칙
export function correctAnswer(item, mode) {
  if (mode === 'eye') return item.eye.answer
  const ear = item.ear
  return ear.type === 'ox' ? ear.answer : EAR_SIDES[ear.choices.indexOf(ear.answer)]
}

export const grade = (item, mode, answer) => answer === correctAnswer(item, mode)

// 답한 뒤 "정답" 표시를 붙일 칸인지. 귀(반)·눈(칸) 모두 같은 규칙(SPEC 6.3)
export const markedRight = (answered, value, right) => answered && value === right

const numbered = (question, choices) => [question, ...choices.map((c, i) => `${i + 1}번, ${c}.`)].join(' ')

// 소리로 읽을 글. mp3가 없을 때 기기 음성으로 읽는다. 서버 quiz.speech_texts와 같은 글
export function spokenText(item, mode) {
  if (mode === 'eye') return numbered(item.eye.question, item.eye.choices)
  return item.ear.type === 'two' ? numbered(item.ear.question, item.ear.choices) : item.ear.question
}

// 문제 하나의 흐름: ask(또롱 + 문제 읽기) → wait(답 대기) → answered | skipped.
// 무응답이면 한 번 더 읽고, 또 없으면 건너뜀. 외부 끊김(paused) 동안은 답·시간 초과를 받지 않고,
// 끝나면 처음부터 다시 읽으며 건너뜀으로 세지 않는다(DEC-025, DEC-026). reads는 다시 읽을 때마다 늘어난다
// held: 배경음이 끊긴 채(해설·건너뜀 중 통화 등) 다음 문제가 열리면 끊김 상태로 시작한다(DEC-026)
export const quizStart = (held = false) => ({ phase: held ? 'paused' : 'ask', tries: 0, reads: 1 })

export const canAnswer = (s) => s.phase === 'ask' || s.phase === 'wait'

export function quizStep(s, event) {
  const reread = (tries) => ({ phase: 'ask', tries, reads: s.reads + 1 })
  switch (event) {
    case 'asked':
      return s.phase === 'ask' ? { ...s, phase: 'wait' } : s
    case 'timeout':
      if (s.phase !== 'wait') return s
      return s.tries === 0 ? reread(1) : { ...s, phase: 'skipped' }
    case 'answer':
      return canAnswer(s) ? { ...s, phase: 'answered' } : s
    case 'replay':
      return canAnswer(s) ? reread(s.tries) : s
    case 'interrupt':
      return canAnswer(s) ? { ...s, phase: 'paused' } : s
    case 'resume':
      return s.phase === 'paused' ? reread(0) : s
    default:
      return s
  }
}

// 구간 from(듣기·퀴즈) 다음: 퀴즈 구간이면 {quiz}, 들을 구간이면 {listen}, 없으면 {done}
export function nextStop(segments, from) {
  for (let i = from + 1; i < segments.length; i++) {
    if (segments[i].kind === 'quiz') return { quiz: i }
    if (PLAYABLE.includes(segments[i].kind)) return { listen: i }
  }
  return { done: true }
}

// 지나온 퀴즈 구간에서 답하지 않은(건너뛴) 문제 번호(DEC-101). index는 지금 들을 구간, 끝까지 들었으면 -1
export function leftQuizIds(plan, index) {
  const passed = plan.segments.flatMap((s, i) => (s.kind === 'quiz' && (index < 0 || i < index) ? (s.quiz_ids ?? []) : []))
  return (plan.unanswered ?? []).filter((id) => passed.includes(id))
}

// leftQuizIds에 줄 위치: 이동이 끝났으면(정리 카드가 있으면) 끝까지 간 것으로 본다
export const heardIndex = (storage, planId, plan) => (plan.summary ? -1 : readPosition(storage, planId, plan.segments).index)

export function saveQuizAt(storage, planId, seg, n) {
  storage.setItem(quizKey(planId), JSON.stringify({ seg, n }))
}

// 지금 풀 퀴즈 구간과 그 안의 문제 순서. 없거나 이 계획과 맞지 않으면 첫 퀴즈 구간의 처음
export function readQuizAt(storage, planId, segments) {
  try {
    const { seg, n } = JSON.parse(storage.getItem(quizKey(planId)))
    if (segments[seg]?.kind === 'quiz' && Number.isInteger(n) && n >= 0) return { seg, n }
  } catch {
    // 저장값이 없거나 깨짐
  }
  return { seg: segments.findIndex((s) => s.kind === 'quiz'), n: 0 }
}

export const showHint = (storage) => (Number(storage.getItem(HINT_KEY)) || 0) < HINT_LIMIT
export const countHint = (storage) => storage.setItem(HINT_KEY, String((Number(storage.getItem(HINT_KEY)) || 0) + 1))

// 퀴즈 화면에 있는 동안 한 요소에서 계속 반복하는 배경음(DEC-079). iOS가 확실히 재생하는 44.1kHz 모노 16비트 PCM,
// 들리지 않을 만큼 작은(±4, 약 -78dBFS) 고정 패턴. 재생이 사용자 조작 없이 멈추면 외부 끊김으로 본다
export function quietWav(seconds = 30, rate = 44100) {
  const count = seconds * rate
  const size = count * 2
  const buf = new DataView(new ArrayBuffer(44 + size))
  const text = (at, s) => [...s].forEach((ch, i) => buf.setUint8(at + i, ch.charCodeAt(0)))
  text(0, 'RIFF')
  buf.setUint32(4, 36 + size, true)
  text(8, 'WAVE')
  text(12, 'fmt ')
  buf.setUint32(16, 16, true)
  buf.setUint16(20, 1, true) // PCM
  buf.setUint16(22, 1, true) // 모노
  buf.setUint32(24, rate, true)
  buf.setUint32(28, rate * 2, true)
  buf.setUint16(32, 2, true)
  buf.setUint16(34, 16, true)
  text(36, 'data')
  buf.setUint32(40, size, true)
  for (let i = 0; i < count; i++) buf.setInt16(44 + i * 2, (i % 9) - 4, true) // -4…4 반복
  return new Uint8Array(buf.buffer)
}
