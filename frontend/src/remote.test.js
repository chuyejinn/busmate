import { describe, expect, it } from 'vitest'
import { VOICE_COPY } from './constants'
import { REMOTE_ACTIONS, TAP_WINDOW_MS, bedCut, bindRemote, lockInfo, remoteInput, tapPrompts, tapWindows, tryPlay, unlockMedia, untilStopped } from './remote'

const OX = {
  concept: '풀링층 가중치',
  ear: { type: 'ox', question: '풀링층에는 학습하는 가중치가 있다', answer: 'X' },
  eye: { question: '2×2 맥스 풀링 뒤 크기는?', choices: ['반으로', '그대로', '두 배', '채널 반'], answer: 0 },
}
const TWO = {
  concept: '맥스 풀링',
  ear: { type: 'two', question: '가장 큰 값을 고르는 풀링은?', choices: ['맥스 풀링', '평균 풀링'], answer: '맥스 풀링' },
  eye: OX.eye,
}
const SEGMENTS = [
  { kind: 'listen', title: 'CNN 복습' },
  { kind: 'quiz', title: '퀴즈' },
  { kind: 'listen', title: '풀링' },
]

describe('잠금화면 ⏭/⏮ 답(SPEC 6.2)', () => {
  it('⏭ = O, ⏮ = X, 입력 방법 lock_screen', () => {
    expect(remoteInput('nexttrack', { phase: 'wait', mode: 'ear', slot: null })).toEqual({ answer: 'O', input: 'lock_screen' })
    expect(remoteInput('previoustrack', { phase: 'wait', mode: 'ear', slot: null })).toEqual({ answer: 'X', input: 'lock_screen' })
  })
  it('문제를 읽는 중에도 언제든 받는다', () => {
    expect(remoteInput('nexttrack', { phase: 'ask', mode: 'ear', slot: null })).toEqual({ answer: 'O', input: 'lock_screen' })
  })
  it('답한 뒤·건너뜀 뒤·눈 모드에서는 받지 않는다', () => {
    expect(remoteInput('nexttrack', { phase: 'answered', mode: 'ear', slot: null })).toBeNull()
    expect(remoteInput('nexttrack', { phase: 'skipped', mode: 'ear', slot: null })).toBeNull()
    expect(remoteInput('nexttrack', { phase: 'wait', mode: 'eye', slot: null })).toBeNull()
  })
})

describe('이어폰 한 번 톡(SPEC 6.2, 6.3)', () => {
  it('play·pause 모두 지금 묻는 구간의 답, 입력 방법 earbud', () => {
    expect(remoteInput('pause', { phase: 'wait', mode: 'ear', slot: 'O' })).toEqual({ answer: 'O', input: 'earbud' })
    expect(remoteInput('play', { phase: 'wait', mode: 'ear', slot: 'X' })).toEqual({ answer: 'X', input: 'earbud' })
  })
  it('묻는 구간 밖(문제 읽는 중, 구간 없음)의 톡은 답이 아니다', () => {
    expect(remoteInput('pause', { phase: 'ask', mode: 'ear', slot: 'O' })).toBeNull()
    expect(remoteInput('pause', { phase: 'wait', mode: 'ear', slot: null })).toBeNull()
  })
  it('O → X 순서로 묻고, 2지선다는 1번 → 2번으로 묻는다', () => {
    expect(tapPrompts(OX, VOICE_COPY.quiz)).toEqual([
      { side: 'O', text: 'O면 지금 톡' },
      { side: 'X', text: 'X면 지금 톡' },
    ])
    expect(tapPrompts(TWO, VOICE_COPY.quiz).map((p) => p.side)).toEqual(['O', 'X'])
    expect(tapPrompts(TWO, VOICE_COPY.quiz)[0].text).toContain('1번')
  })
  it('구간마다 안내를 읽기 전에 구간을 열고 3초 기다린 뒤 다음 구간, 끝나면 닫는다', async () => {
    const log = []
    const done = await tapWindows(tapPrompts(OX, VOICE_COPY.quiz), {
      say: async (t) => log.push(`say ${t}`),
      sleep: async (ms) => log.push(`sleep ${ms}`),
      setSlot: (s) => log.push(`slot ${s}`),
      alive: () => true,
    })
    expect(TAP_WINDOW_MS).toBe(3000)
    expect(done).toBe(true)
    expect(log).toEqual(['slot O', 'say O면 지금 톡', 'sleep 3000', 'slot X', 'say X면 지금 톡', 'sleep 3000', 'slot null'])
  })
  it('도중에 답하거나 끊기면(alive false) 멈추고 시간 초과로 치지 않는다', async () => {
    let alive = true
    const slots = []
    const done = await tapWindows(tapPrompts(OX, VOICE_COPY.quiz), {
      say: async () => {
        alive = false
      },
      sleep: async () => {},
      setSlot: (s) => slots.push(s),
      alive: () => alive,
    })
    expect(done).toBe(false)
    expect(slots).toEqual(['O', null])
  })
})

describe('통화·알림 끊김(DEC-026, PRD 9.4 G17·G18)', () => {
  it('끊긴 동안 이어폰 톡은 답이 아니라 이어 듣기', () => {
    expect(remoteInput('pause', { phase: 'paused', mode: 'ear', slot: 'O' })).toEqual({ resume: true })
    expect(remoteInput('play', { phase: 'paused', mode: 'eye', slot: null })).toEqual({ resume: true })
  })
  it('끊긴 동안 잠금화면 ⏭/⏮도 답으로 받지 않는다', () => {
    expect(remoteInput('nexttrack', { phase: 'paused', mode: 'ear', slot: null })).toBeNull()
    expect(remoteInput('previoustrack', { phase: 'paused', mode: 'ear', slot: null })).toBeNull()
  })
})

describe('잠금화면 정보(SPEC 6.2, DESIGN 6)', () => {
  const base = { segments: SEGMENTS, seg: 1 }
  it('귀 모드 문제 동안 제목 "O면 ⏭ / X면 ⏮", 부제에 문제', () => {
    expect(lockInfo({ ...base, item: OX, mode: 'ear', phase: 'wait' }, VOICE_COPY)).toEqual({
      title: 'O면 ⏭ / X면 ⏮',
      artist: '풀링층에는 학습하는 가중치가 있다',
    })
    expect(lockInfo({ ...base, item: OX, mode: 'ear', phase: 'ask' }, VOICE_COPY).title).toBe('O면 ⏭ / X면 ⏮')
  })
  it('2지선다는 부제에 보기까지, 제목은 1번·2번', () => {
    const info = lockInfo({ ...base, item: TWO, mode: 'ear', phase: 'wait' }, VOICE_COPY)
    expect(info.title).toContain('1번')
    expect(info.artist).toBe('가장 큰 값을 고르는 풀링은? 1번, 맥스 풀링. 2번, 평균 풀링.')
  })
  it('채점 뒤·건너뜀 뒤·눈 모드는 듣기용 제목으로 되돌린다', () => {
    const listen = { title: '퀴즈 2/3', artist: '다음: 풀링' }
    expect(lockInfo({ ...base, item: OX, mode: 'ear', phase: 'answered' }, VOICE_COPY)).toEqual(listen)
    expect(lockInfo({ ...base, item: OX, mode: 'ear', phase: 'skipped' }, VOICE_COPY)).toEqual(listen)
    expect(lockInfo({ ...base, item: OX, mode: 'eye', phase: 'wait' }, VOICE_COPY)).toEqual(listen)
  })
})

describe('Media Session 연결', () => {
  it('⏭·⏮·재생·멈춤 핸들러를 걸고, 누르면 그 동작 이름을 넘기고, 풀면 모두 null', () => {
    const handlers = {}
    const ms = { setActionHandler: (a, fn) => (handlers[a] = fn) }
    const got = []
    const unbind = bindRemote(ms, (a) => got.push(a))
    expect(REMOTE_ACTIONS).toEqual(['nexttrack', 'previoustrack', 'play', 'pause'])
    for (const a of REMOTE_ACTIONS) handlers[a]()
    expect(got).toEqual(REMOTE_ACTIONS)
    unbind()
    expect(REMOTE_ACTIONS.every((a) => handlers[a] === null)).toBe(true)
  })
})

// 가짜 <audio>: play()가 resolve/reject하는 Promise를 돌려준다
function fakeMedia(play = () => Promise.resolve()) {
  const el = new EventTarget()
  el.calls = []
  el.src = ''
  el.play = () => {
    el.calls.push('play')
    return play()
  }
  el.pause = () => el.calls.push('pause')
  return el
}

describe('재생 거부를 삼키지 않는다(DEC-079)', () => {
  it('재생되면 true', async () => {
    const log = []
    expect(await tryPlay(fakeMedia(), 'bed', (...a) => log.push(a))).toBe(true)
    expect(log).toEqual([])
  })
  it('거부되면 false를 돌려주고 이름·오류를 기록한다', async () => {
    const log = []
    const err = Object.assign(new Error('denied'), { name: 'NotAllowedError' })
    const ok = await tryPlay(fakeMedia(() => Promise.reject(err)), 'clip', (...a) => log.push(a))
    expect(ok).toBe(false)
    expect(log).toHaveLength(1)
    expect(log[0].join(' ')).toContain('clip')
    expect(log[0].join(' ')).toContain('NotAllowedError')
  })
  it('play()가 바로 예외를 던져도 false', async () => {
    const el = fakeMedia()
    el.play = () => {
      throw new Error('boom')
    }
    expect(await tryPlay(el, 'bed', () => {})).toBe(false)
  })
})

describe('배경음이 앱 조작 없이 멈춰 있으면 끊김(DEC-026, DEC-079)', () => {
  it('앱이 멈춘 것도, 끝난 것도 아니고 멈춰 있으면 끊김', () => {
    expect(bedCut({ paused: true, ended: false }, false)).toBe(true)
    expect(bedCut({ paused: true, ended: false }, true)).toBe(false)
    expect(bedCut({ paused: false, ended: false }, false)).toBe(false)
    expect(bedCut({ paused: true, ended: true }, false)).toBe(false)
  })
})

describe('문제·안내·해설 소리가 멈추면 다음으로(DEC-079)', () => {
  for (const type of ['ended', 'pause', 'error']) {
    it(`${type}이면 끝난 것으로 본다`, async () => {
      const el = fakeMedia()
      const stopped = untilStopped(el)
      el.dispatchEvent(new Event(type))
      expect(await stopped).toBe(type)
    })
  }
})

describe('두 번째 소리 요소 잠금 풀기(DEC-079)', () => {
  it('사용자 조작 안에서 재생하자마자 멈춘다(소리는 나지 않음)', () => {
    const el = fakeMedia()
    unlockMedia(el, 'blob:quiet')
    expect(el.src).toBe('blob:quiet')
    expect(el.calls).toEqual(['play', 'pause'])
  })
  it('이미 틀려고 넣어 둔 소리(src)가 있으면 건드리지 않는다(문제를 끊지 않게)', async () => {
    const el = fakeMedia()
    el.src = 'blob:question'
    expect(await unlockMedia(el, 'blob:quiet')).toBe(false)
    expect(el.src).toBe('blob:question')
    expect(el.calls).toEqual([])
  })
  it('바로 멈춰서 생기는 AbortError는 풀린 것(true)으로, 거부로 기록하지 않고, 다른 거부는 기록하고 false', async () => {
    const log = []
    const abort = Object.assign(new Error('aborted'), { name: 'AbortError' })
    expect(await unlockMedia(fakeMedia(() => Promise.reject(abort)), 'blob:q', (...a) => log.push(a))).toBe(true)
    expect(log).toEqual([])
    const denied = Object.assign(new Error('denied'), { name: 'NotAllowedError' })
    expect(await unlockMedia(fakeMedia(() => Promise.reject(denied)), 'blob:q', (...a) => log.push(a))).toBe(false)
    expect(log).toHaveLength(1)
  })
})
