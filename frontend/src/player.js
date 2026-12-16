// 듣기 화면(3-1)의 순수 로직. 화면·오디오 없이 vitest로 테스트한다(DEC-052).
import { PLAYBACK_RATES } from './constants'

export const REPLAY_SEC = 10 // "다시": 약 10초 뒤로(SPEC 5.2)
export const PLAYABLE = ['listen', 'summary'] // 음성으로 듣는 구간. 퀴즈는 퀴즈 화면(task6)
const RATE_KEY = 'playbackRate'
const positionKey = (planId) => `listen:${planId}`

export const nextRate = (rate) => PLAYBACK_RATES[(PLAYBACK_RATES.indexOf(rate) + 1) % PLAYBACK_RATES.length]

export function readRate(storage) {
  const rate = Number(storage.getItem(RATE_KEY))
  return PLAYBACK_RATES.includes(rate) ? rate : 1
}

export const saveRate = (storage, rate) => storage.setItem(RATE_KEY, String(rate))

export const replayTime = (time) => Math.max(0, time - REPLAY_SEC)

export function formatTime(sec) {
  const s = Number.isFinite(sec) ? Math.floor(sec) : 0
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

// from 다음의 들을 구간 번호, 없으면 -1
export function nextPlayable(segments, from) {
  for (let i = from + 1; i < segments.length; i++) if (PLAYABLE.includes(segments[i].kind)) return i
  return -1
}

export function savePosition(storage, planId, index, time) {
  storage.setItem(positionKey(planId), JSON.stringify({ index, time }))
}

export const saveHeardAll = (storage, planId, segments) => savePosition(storage, planId, segments.length, 0)

export const clearPosition = (storage, planId) => storage.removeItem(positionKey(planId))

// 저장한 구간·위치. 없거나 이 계획과 맞지 않으면 첫 들을 구간의 처음.
export function readPosition(storage, planId, segments) {
  try {
    const { index, time } = JSON.parse(storage.getItem(positionKey(planId)))
    // 끝까지 들었지만 갈아탈 버스가 남아 이동을 끝내지 않은 상태(DEC-100): saveHeardAll이 구간 수를 넣어 둔다
    if (index === segments.length) return { index: -1, time: 0 }
    if (PLAYABLE.includes(segments[index]?.kind)) return { index, time: Math.max(0, Number(time) || 0) }
  } catch {
    // 저장값이 없거나 깨짐
  }
  return { index: nextPlayable(segments, -1), time: 0 }
}

// "다음 할 것": 퀴즈면 '퀴즈', 아니면 구간 제목. 마지막이면 null
export function nextLabel(segments, index, copy) {
  const next = segments[index + 1]
  if (!next) return null
  return next.kind === 'quiz' ? copy.nextQuiz : next.title
}

// 잠금화면 정보(SPEC 5.4): 제목 "CNN 복습 3/5", 부제 "다음: 퀴즈"
export function mediaInfo(segments, index, copy) {
  const label = nextLabel(segments, index, copy)
  return {
    title: `${segments[index].title} ${index + 1}/${segments.length}`,
    artist: label ? copy.next(label) : '',
  }
}
