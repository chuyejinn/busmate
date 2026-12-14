// 잠금화면 퀴즈판·이어폰 한 번 톡(SPEC 6.2, 6.3, DESIGN 6). 화면·오디오 없이 vitest로 테스트한다(DEC-052).
import { mediaInfo } from './player'
import { EAR_SIDES, canAnswer, spokenText } from './quiz'

export const REMOTE_ACTIONS = ['nexttrack', 'previoustrack', 'play', 'pause']
export const TAP_WINDOW_MS = 3000 // "O면 지금 톡" 뒤 기다리는 시간(SPEC 6.3 각 3초)
const LOCK_KEYS = { nexttrack: 'O', previoustrack: 'X' } // ⏭ = O(1번), ⏮ = X(2번)

// 잠금화면·이어폰 동작 하나를 답으로 바꾼다. 끊긴 동안(paused)은 답이 아니라 이어 듣기(DEC-026).
// slot: 이어폰에게 지금 묻는 자리('O'/'X'), 묻는 중이 아니면 null
export function remoteInput(action, { phase, mode, slot }) {
  const tap = action === 'play' || action === 'pause'
  if (phase === 'paused') return tap ? { resume: true } : null
  if (mode !== 'ear' || !canAnswer({ phase })) return null
  if (LOCK_KEYS[action]) return { answer: LOCK_KEYS[action], input: 'lock_screen' }
  if (tap && phase === 'wait' && slot) return { answer: slot, input: 'earbud' }
  return null
}

// 이어폰에게 묻는 순서: O(1번) → X(2번)
export const tapPrompts = (item, copy) => EAR_SIDES.map((side, i) => ({ side, text: copy.tapNow[item.ear.type][i] }))

// 자리마다 구간을 열고 안내를 읽은 뒤 3초 기다린다. 끝까지 가면 true(답 없음), 도중에 멈추면 false
export async function tapWindows(prompts, { say, sleep, setSlot, alive }) {
  for (const p of prompts) {
    if (!alive()) break
    setSlot(p.side)
    await say(p.text)
    if (!alive()) break
    await sleep(TAP_WINDOW_MS)
  }
  setSlot(null)
  return alive()
}

// 잠금화면 정보: 귀 모드 문제 동안은 퀴즈판, 채점 뒤에는 듣기용 "구간 n/N"으로 되돌린다
export function lockInfo({ segments, seg, item, mode, phase }, copy) {
  if (item && mode === 'ear' && (canAnswer({ phase }) || phase === 'paused')) {
    return { title: copy.quiz.lockTitle[item.ear.type], artist: spokenText(item, 'ear') }
  }
  return mediaInfo(segments, seg, copy.listen)
}

export function bindRemote(ms, onAction) {
  for (const a of REMOTE_ACTIONS) ms.setActionHandler(a, () => onAction(a))
  return () => REMOTE_ACTIONS.forEach((a) => ms.setActionHandler(a, null))
}

// 재생 시도. 거부(아이폰 자동 재생 제한 등)를 삼키지 않고 기록하고 false를 돌려준다(DEC-079)
export async function tryPlay(el, name, log = console.warn) {
  try {
    await el.play()
    return true
  } catch (err) {
    log(`[${name}] play() 거부`, err?.name, err?.message)
    return false
  }
}

// 배경음이 앱 조작 없이 멈춰 있음(통화 등 외부 끊김). ownPause: 앱이 직접 멈춤
export const bedCut = (el, ownPause) => el.paused && !el.ended && !ownPause

// 소리 하나가 끝나거나(ended) 멈추거나(pause: 앱·통화) 실패하면(error) 그 이벤트 이름으로 끝난다
export function untilStopped(el) {
  return new Promise((resolve) => {
    const types = ['ended', 'pause', 'error']
    const done = (e) => {
      types.forEach((t) => el.removeEventListener(t, done))
      resolve(e.type)
    }
    types.forEach((t) => el.addEventListener(t, done))
  })
}

// 사용자 조작 안에서 한 번 재생 → 바로 멈춤. 아이폰은 이렇게 한 번 재생한 요소만 나중에 조작 없이 재생한다(DEC-079)
// 풀렸으면(바로 멈춰서 생기는 AbortError 포함) true
// 이미 틀려고 넣어 둔 소리가 있으면 그 소리를 끊지 않게 건드리지 않는다(false, 다음 조작 때 다시)
export function unlockMedia(el, src, log = console.warn) {
  if (el.src) return Promise.resolve(false)
  el.src = src
  const played = Promise.resolve(el.play()).then(
    () => true,
    (err) => err?.name === 'AbortError' || (log('[unlock] play() 거부', err?.name, err?.message), false),
  )
  el.pause()
  return played
}
