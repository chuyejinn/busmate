// 듣기·퀴즈 화면이 함께 쓰는 소리. 브라우저(특히 아이폰)는 사용자가 누른 뒤 재생한 요소만 이어서 자동 재생하므로
// <audio> 하나를 앱이 켜져 있는 동안 두 화면이 함께 쓴다(DEC-065). 퀴즈 화면은 문제·해설용 요소를 하나 더 쓴다(DEC-079).
import { api } from './api'
import { quietWav } from './quiz'
import { unlockMedia } from './remote'

let audio = null
let clip = null

const hiddenAudio = () => {
  const el = new Audio()
  el.preload = 'auto'
  document.body.appendChild(el) // 화면에는 보이지 않는다(controls 없음)
  return el
}

export function sharedAudio() {
  if (!audio) {
    audio = hiddenAudio()
  }
  return audio
}

// 퀴즈 화면의 문제·안내·해설 소리. 그동안 함께 쓰는 요소는 배경음을 끊김 없이 반복한다(DEC-079)
export const clipAudio = () => (clip ||= hiddenAudio())

let unlocking = false
function unlockClip() {
  const el = clipAudio()
  if (unlocking || !el.paused || el.src) return // 틀려고 넣어 둔 문제 소리를 끊지 않게
  unlocking = true
  const src = URL.createObjectURL(new Blob([quietWav(1)], { type: 'audio/wav' }))
  unlockMedia(el, src).then((ok) => {
    unlocking = false
    if (el.paused && el.src === src) {
      el.removeAttribute('src') // 잠금화면 재생 정보에 멈춘 소리로 남지 않게
      el.load()
    }
    URL.revokeObjectURL(src)
    if (!ok) return // 다음 조작 때 다시
    document.removeEventListener('touchend', unlockClip, true)
    document.removeEventListener('click', unlockClip, true)
  })
}
// 앱의 첫 사용자 조작(로그인·홈 버튼 등) 때 퀴즈의 두 번째 요소도 재생 권한을 받아 둔다(DEC-079)
document.addEventListener('touchend', unlockClip, true)
document.addEventListener('click', unlockClip, true)

// 받은 mp3(Blob URL). 계획이 끝날 때까지 보관하고, 끊기면 여기까지 재생한다(SPEC 5.4)
const blobs = new Map()

export const hasAudio = (audioId) => blobs.has(audioId)

export async function fetchAudio(audioId) {
  if (blobs.has(audioId)) return blobs.get(audioId)
  const res = await api(`/audio/${audioId}`)
  if (!res.ok) throw new Error(`audio ${res.status}`)
  const url = URL.createObjectURL(await res.blob())
  blobs.set(audioId, url)
  return url
}

export function releaseAudio() {
  for (const url of blobs.values()) URL.revokeObjectURL(url)
  blobs.clear()
}

// 효과음(Web Audio, SPEC 5.5): 또롱 = 퀴즈 시작, 띵 = 정답, 뚱 = 오답. [주파수 Hz, 시작 초, 길이 초]
const SOUNDS = {
  dorong: [
    [784, 0, 0.16],
    [1047, 0.14, 0.24],
  ],
  ding: [[1319, 0, 0.35]],
  dung: [[196, 0, 0.4]],
}
let ctx = null

// 끝나는 시간(ms)을 돌려준다. Web Audio가 없으면 0
export function effect(name) {
  const Ctx = window.AudioContext || window.webkitAudioContext
  if (!Ctx) return 0
  ctx = ctx || new Ctx()
  ctx.resume().catch(() => {})
  let end = 0
  for (const [freq, start, len] of SOUNDS[name]) {
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    const t = ctx.currentTime + start
    osc.frequency.value = freq
    gain.gain.setValueAtTime(0.25, t)
    gain.gain.exponentialRampToValueAtTime(0.001, t + len)
    osc.connect(gain).connect(ctx.destination)
    osc.start(t)
    osc.stop(t + len)
    end = Math.max(end, start + len)
  }
  return end * 1000
}
