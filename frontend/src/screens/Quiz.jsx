import { moreToRide } from '../trip'
import { useEffect, useRef, useState } from 'react'
import { APP_NAME, VOICE_COPY } from '../constants'
import { api, getJson } from '../api'
import Icon from '../components/Icon'
import { clipAudio, effect, fetchAudio, sharedAudio } from '../media'
import { readPosition, readRate, saveHeardAll, savePosition } from '../player'
import {
  EAR_SIDES,
  canAnswer,
  leftQuizIds,
  correctAnswer,
  countHint,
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
} from '../quiz'
import { bedCut, bindRemote, lockInfo, remoteInput, tapPrompts, tapWindows, tryPlay, untilStopped } from '../remote'

const C = VOICE_COPY.quiz
const WAIT_MS = 8000 // 문제를 다 읽은 뒤 답을 기다리는 시간(DEC-066)
const LONG_PRESS_MS = 600 // 이보다 오래 누르면 다시 듣기
const NEXT_MS = 1500 // 해설·건너뜀 뒤 다음 문제까지
const RESUME_MS = 3000 // 외부 끊김 뒤 다시 재생을 시도하는 간격(듣기 화면과 같음)

// 재생 순서. 새 소리를 틀 때마다 늘리고, 끝난 뒤 순서가 바뀌었으면 이어지는 동작을 하지 않는다
let turn = 0
// 앱이 직접 배경음을 멈췄음(멈춤·src 바꿈). 다음 play 이벤트까지의 pause 이벤트는 외부 끊김이 아니다
let ownPause = false
let bedUrl = null
const bedSrc = () => (bedUrl ||= URL.createObjectURL(new Blob([quietWav()], { type: 'audio/wav' })))
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// 배경음: 퀴즈 화면에 있는 동안 함께 쓰는 <audio>(사용자 조작으로 재생 권한을 받은 요소)에서 끊김 없이 반복한다.
// 잠금화면 재생 정보·⏭/⏮·이어폰 톡이 계속 이 앱으로 오게 한다(DEC-079)
function playBed() {
  const bed = sharedAudio()
  if (bed.src !== bedSrc()) {
    ownPause = true
    bed.loop = true
    bed.src = bedSrc()
  }
  return tryPlay(bed, 'quiz bed')
}

// 문제·안내·해설 소리만 멈춘다. 배경음은 그대로
function stopClip() {
  const clip = clipAudio()
  clip.pause()
  if (clip.src) {
    clip.removeAttribute('src') // 멈춘 소리가 잠금화면 재생 정보로 남지 않게
    clip.load()
  }
  speechSynthesis.cancel()
}

// 화면을 떠날 때: 배경음까지 멈춘다
function stopAll() {
  stopClip()
  ownPause = true
  sharedAudio().pause()
}

// 기기 음성. 끝 이벤트가 오지 않는 브라우저도 있어 글 길이만큼 지나면 끝난 것으로 본다
function say(text) {
  return new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'ko-KR'
    u.rate = readRate(localStorage)
    u.onend = u.onerror = () => resolve()
    setTimeout(resolve, 3000 + text.length * 250)
    speechSynthesis.speak(u)
  })
}

// 서버 mp3를 두 번째 요소로 배경음 위에 끝까지 튼다. 없거나 받지 못하거나 재생이 거부되면 같은 글을 기기 음성으로(SPEC 5.4)
async function playClip(audioId, text, my) {
  let url = null
  if (audioId) url = await fetchAudio(audioId).catch((err) => console.warn('[quiz clip] mp3 받기 실패', err?.message))
  if (turn !== my) return
  if (url) {
    const clip = clipAudio()
    clip.src = url
    clip.defaultPlaybackRate = readRate(localStorage)
    clip.playbackRate = readRate(localStorage)
    const stopped = untilStopped(clip) // 끝·멈춤(앱·통화)·오류 어느 것이든 다음으로
    if (await tryPlay(clip, 'quiz clip')) {
      if ((await stopped) !== 'error') return
    }
  }
  if (turn === my) await say(text)
}

// 반쪽 터치: 떼면 답, 길게 누르면 다시 듣기(Pointer Events)
function useLongPress(onTap, onLong) {
  const timer = useRef(null)
  const clear = () => {
    clearTimeout(timer.current)
    timer.current = null
  }
  return {
    onPointerDown: () => {
      clear()
      timer.current = setTimeout(() => {
        timer.current = null
        onLong()
      }, LONG_PRESS_MS)
    },
    onPointerUp: () => {
      if (!timer.current) return
      clear()
      onTap()
    },
    onPointerLeave: clear,
    onPointerCancel: clear,
    onContextMenu: (e) => e.preventDefault(),
  }
}

function Half({ i, label, children, className, mark, onAnswer, onReplay }) {
  const press = useLongPress(() => onAnswer(EAR_SIDES[i]), onReplay)
  return (
    <button className={className} {...press}>
      {children}
      <span>{label}</span>
      {mark && <em className="cell-ok">{C.rightMark}</em>}
    </button>
  )
}

// 누른 칸: 정답이면 코랄, 오답이면 회색 + 점선
const pickClass = (base, value, picked, answer) => (picked !== value ? base : value === answer ? `${base} pick-ok` : `${base} pick-no`)

function wrongText(item, mode) {
  const right = correctAnswer(item, mode)
  if (mode === 'eye') return { show: C.wrongEye(right + 1), say: C.sayWrongNo(right + 1) }
  if (item.ear.type === 'two') return { show: C.wrongEye(EAR_SIDES.indexOf(right) + 1), say: C.sayWrongNo(EAR_SIDES.indexOf(right) + 1) }
  return { show: C.wrongEar(right), say: C.sayWrongSide(right) }
}

export default function Quiz({ go, path, quizMode, setQuizMode }) {
  const planId = path.split('/')[2]
  const left = path.endsWith('/left') // 미션에서 들어온 "안 푼 문제만 다시"(DEC-101). 구간 대신 그 문제들만 낸다
  const [plan, setPlan] = useState(null)
  const [failed, setFailed] = useState(false)
  const [at, setAt] = useState(null) // {seg: 퀴즈 구간, n: 그 구간에서 몇 번째 문제}
  const [mode, setMode] = useState(quizMode) // 이 문제의 모드. 바꾸면 다음 문제부터(SPEC 6.1)
  const [st, setSt] = useState(quizStart)
  const [picked, setPicked] = useState(null)
  const [results, setResults] = useState([]) // 이 구간 문제마다 true(맞힘)·false·null(건너뜀)
  const [hint, setHint] = useState(false)
  const [saveFailed, setSaveFailed] = useState(false)
  const latest = useRef({})
  const slot = useRef(null) // 이어폰에게 지금 묻는 자리('O'/'X'). 묻는 중이 아니면 null

  const idsOf = (p, seg) => (left ? p.left : seg >= 0 ? (p.segments[seg].quiz_ids ?? []) : [])
  const ids = plan && at ? idsOf(plan, at.seg) : []
  const quizId = at ? ids[at.n] : undefined
  const item = quizId === undefined ? null : plan.quiz[quizId]

  // 문제 열기. 구간 문제를 다 풀었으면 이어지는 퀴즈 구간, 아니면 다음 들을 구간으로 돌아간다
  const open = (p, a) => {
    turn += 1
    const groupIds = idsOf(p, a.seg)
    if (a.n < groupIds.length) {
      if (!left) saveQuizAt(localStorage, planId, a.seg, a.n)
      setAt(a)
      setMode(latest.current.quizMode)
      setSt(quizStart(bedCut(sharedAudio(), ownPause))) // 해설·건너뜀 중 끊겼으면 끊김 상태로(건너뜀 기록 방지)
      setPicked(null)
      setSaveFailed(false)
      setHint(showHint(localStorage))
      countHint(localStorage)
      return
    }
    if (left) {
      stopAll()
      go('/missions')
      return
    }
    const next = a.seg >= 0 ? nextStop(p.segments, a.seg) : { listen: -1 }
    if (next.quiz !== undefined) {
      setResults([])
      open(p, { seg: next.quiz, n: 0 })
      return
    }
    stopAll()
    if (next.done) {
      // 갈아탈 버스가 남았으면 이동을 끝내지 않고 듣기 화면에서 "탔어요"를 기다린다(DEC-100)
      getJson(`/plans/${planId}/position`)
        .catch(() => null)
        .then((pos) => {
          if (moreToRide(pos)) {
            saveHeardAll(localStorage, planId, p.segments)
            go(`/trip/${planId}`)
          } else go(`/summary/${planId}`)
        })
      return
    }
    if (next.listen >= 0) savePosition(localStorage, planId, next.listen, 0)
    go(`/trip/${planId}`)
  }

  useEffect(() => {
    playBed() // 문제를 불러오는 동안에도 끊기지 않게 먼저 튼다
    // 배경음이 거부됐으면 다음 화면 터치 때 다시(사용자 조작 안의 재생은 허용된다)
    const kick = () => sharedAudio().paused && playBed()
    document.addEventListener('touchend', kick, true)
    document.addEventListener('click', kick, true)
    api(`/plans/${planId}`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((p) => {
        if (left) p.left = leftQuizIds(p, readPosition(localStorage, planId, p.segments).index)
        setPlan(p)
        open(p, left ? { seg: -1, n: 0 } : readQuizAt(localStorage, planId, p.segments))
      })
      .catch(() => setFailed(true))
    return () => {
      turn += 1 // 화면을 떠나면 이어지던 해설·다음 문제를 멈춘다
      document.removeEventListener('touchend', kick, true)
      document.removeEventListener('click', kick, true)
      stopAll()
    }
    // 처음 한 번만 불러온다
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [planId])

  // 또롱 → 문제 읽기 → 답 대기(SPEC 6.3)
  useEffect(() => {
    if (!item || st.phase !== 'ask') return undefined
    const my = ++turn
    stopClip()
    let alive = true
    sleep(effect('dorong')).then(async () => {
      if (!alive || turn !== my) return
      await playClip(mode === 'eye' ? item.eye.audio_id : item.ear.audio_id, spokenText(item, mode), my)
      if (alive && turn === my) setSt((s) => quizStep(s, 'asked'))
    })
    return () => {
      alive = false
    }
  }, [item, mode, st.phase, st.reads])

  // 답 대기(배경음은 화면에 있는 동안 계속 반복 중): 시간이 지나면 한 번 더 → 건너뜀.
  // 귀 모드는 이어폰에게 "O면 지금 톡"(3초) → "X면 지금 톡"(3초)으로 묻고, 그 뒤를 시간 초과로 본다(SPEC 6.3)
  useEffect(() => {
    if (st.phase !== 'wait') return undefined
    const my = ++turn
    let alive = true
    const timeUp = () => {
      if (!alive || turn !== my) return
      if (st.tries > 0) latest.current.skip()
      else setSt((s) => quizStep(s, 'timeout')) // 한 번 더 읽는다
    }
    let timer = null
    if (mode === 'ear') {
      tapWindows(tapPrompts(item, C), {
        say,
        sleep,
        setSlot: (side) => (slot.current = side),
        alive: () => alive && turn === my,
      }).then((noAnswer) => noAnswer && timeUp())
    } else {
      timer = setTimeout(timeUp, WAIT_MS)
    }
    return () => {
      alive = false
      clearTimeout(timer)
      slot.current = null
    }
  }, [item, mode, st.phase, st.reads, st.tries])

  // 외부 끊김 동안은 타이머 없이 다시 재생만 시도한다. 재생되면 그 문제를 처음부터(DEC-026)
  useEffect(() => {
    if (st.phase !== 'paused') return undefined
    speechSynthesis.cancel() // 묻던 "O면 지금 톡" 안내도 멈춘다
    const retry = () => sharedAudio().paused && playBed()
    const timer = setInterval(retry, RESUME_MS)
    const onVisible = () => document.visibilityState === 'visible' && retry()
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [st.phase])

  // 배경음(함께 쓰는 <audio>): 앱이 멈추지 않았는데 멈추면 끊김, 끊긴 뒤 다시 재생되면 끝
  useEffect(() => {
    const audio = sharedAudio()
    const onPause = () => {
      if (ownPause || audio.ended) return
      setSt((s) => quizStep(s, 'interrupt'))
    }
    const onPlay = () => {
      ownPause = false // 이 앞에 쌓인 pause 이벤트(앱이 멈춤·src 바꿈)까지 지났다
      if (latest.current.phase === 'paused') setSt((s) => quizStep(s, 'resume'))
    }
    audio.addEventListener('pause', onPause)
    audio.addEventListener('play', onPlay)
    return () => {
      audio.removeEventListener('pause', onPause)
      audio.removeEventListener('play', onPlay)
    }
  }, [])

  // 잠금화면 ⏭/⏮·이어폰 톡(Media Session). 끊긴 동안의 톡은 답이 아니라 이어 듣기(DEC-026)
  useEffect(() => {
    if (!('mediaSession' in navigator)) return undefined
    return bindRemote(navigator.mediaSession, (action) => latest.current.remote(action))
  }, [])

  // 잠금화면 정보: 귀 모드 문제 동안 "O면 ⏭ / X면 ⏮" + 문제, 채점 뒤에는 듣기용으로 되돌림
  useEffect(() => {
    if (!('mediaSession' in navigator) || !plan || !at || at.seg < 0) return
    const info = lockInfo({ segments: plan.segments, seg: at.seg, item, mode, phase: st.phase }, VOICE_COPY)
    navigator.mediaSession.metadata = new MediaMetadata({ ...info, album: APP_NAME })
  }, [plan, at, item, mode, st.phase])

  // 화면을 켜 둘 때는 꺼지지 않게(Wake Lock)
  useEffect(() => {
    if (!navigator.wakeLock) return undefined
    let lock = null
    let stopped = false
    const take = () => {
      if (document.visibilityState !== 'visible') return
      navigator.wakeLock
        .request('screen')
        .then((l) => (stopped ? l.release() : (lock = l)))
        .catch(() => {})
    }
    take()
    document.addEventListener('visibilitychange', take)
    return () => {
      stopped = true
      document.removeEventListener('visibilitychange', take)
      lock?.release().catch(() => {})
    }
  }, [])

  const post = (answer, input = 'tap') =>
    api(`/plans/${planId}/answers`, {
      method: 'POST',
      body: JSON.stringify({ quiz_id: quizId, mode, answer, input }),
    })
      .then((res) => {
        if (!res.ok) throw new Error(String(res.status))
      })
      .catch(() => setSaveFailed(true))

  const next = () => open(plan, { seg: at.seg, n: at.n + 1 })

  // 두 번째도 답이 없으면 건너뜀: answer null로 기록만 하고 다음 문제로(오답 아님, DEC-025)
  const skip = () => {
    const my = ++turn
    stopClip()
    setSt((s) => quizStep(s, 'timeout'))
    post(null)
    setResults((r) => [...r, null])
    setTimeout(() => turn === my && next(), NEXT_MS)
  }

  // 채점 → 띵/뚱 → 결과 한마디 → 해설 → 다음 문제
  const answer = (value, input = 'tap') => {
    if (!item || !canAnswer({ phase: latest.current.phase })) return
    latest.current.phase = 'answered' // 다음 렌더 전에 또 눌러도 한 번만
    const my = ++turn
    stopClip()
    const correct = grade(item, mode, value)
    setSt((s) => quizStep(s, 'answer'))
    setPicked(value)
    setResults((r) => [...r, correct])
    post(value, input)
    ;(async () => {
      await sleep(effect(correct ? 'ding' : 'dung'))
      if (turn !== my) return
      await say(correct ? C.sayCorrect : wrongText(item, mode).say)
      if (turn !== my) return
      await playClip(item.explanation_audio_id, item.explanation, my)
      if (turn !== my) return
      await sleep(NEXT_MS)
      if (turn === my) next()
    })()
  }

  // 잠금화면·이어폰 동작(remote.js가 답·이어 듣기로 바꾼다)
  const remote = (action) => {
    const r = remoteInput(action, { phase: latest.current.phase, mode, slot: slot.current })
    if (!r) return
    if (r.resume) playBed() // 다시 재생되면 그 문제를 처음부터(onPlay)
    else answer(r.answer, r.input)
  }
  // 이벤트·타이머가 읽는 이번 렌더의 값
  useEffect(() => {
    latest.current = { quizMode, phase: st.phase, skip, remote }
  })

  const replay = () => setSt((s) => quizStep(s, 'replay'))
  // 아직 답하지 않은 문제면 바로 그 방식으로 처음부터 다시 낸다. 답한 뒤에는 다음 문제부터(SPEC 6.1)
  const pickMode = (next) => {
    if (next === quizMode && next === mode) return
    setQuizMode(next)
    if (st.phase === 'answered' || st.phase === 'skipped') return
    turn += 1
    stopClip()
    slot.current = null
    setMode(next)
    setPicked(null)
    setSt((s) => ({ ...quizStart(s.phase === 'paused'), reads: s.reads + 1 }))
  }

  if (!item) {
    return (
      <section className="screen black">
        <div className="pad">
          <p className="sub-15 mt-28">{failed ? C.loadError : C.loading}</p>
        </div>
      </section>
    )
  }

  const answered = st.phase === 'answered'
  const done = answered || st.phase === 'skipped'
  const right = correctAnswer(item, mode)
  const eye = mode === 'eye'
  const help = eye ? [C.eyeHelp] : C.earHelp[item.ear.type]
  return (
    <section className="screen black">
      <div className={eye ? 'q-top eye' : 'q-top'}>
        <div className="q-meta">
          <span className="q-switch">
            {C.count(at.n + 1, ids.length)}
            <span className="seg-mini" role="group" aria-label={C.modeSwitch}>
              {['ear', 'eye'].map((m) => (
                <button key={m} className={m === quizMode ? 'on' : ''} aria-pressed={m === quizMode} onClick={() => pickMode(m)}>
                  {VOICE_COPY.modeNames[m]}
                </button>
              ))}
            </span>
            {quizMode !== mode && C.modeNext(VOICE_COPY.modeNames[quizMode])}
          </span>
          <span>{item.concept}</span>
        </div>
        <div className="q-segs">
          {ids.map((id, i) => (
            <i key={id} className={results[i] === true ? 'c' : i === at.n ? 'w' : ''} />
          ))}
        </div>
        <h2 className={eye ? 'q-text eye' : 'q-text'}>{eye ? item.eye.question : item.ear.question}</h2>
        {answered && (
          <div className="q-res">
            <b className={picked === right ? 'q-res-t coral' : 'q-res-t'}>{picked === right ? C.correct : wrongText(item, mode).show}</b>
            <span className="q-res-e">{item.explanation}</span>
            <span className="q-res-s">{item.source_pages.join(' · ')}</span>
            {saveFailed && <span className="q-res-s">{C.saveError}</span>}
          </div>
        )}
        {st.phase === 'skipped' && <p className="q-help">{C.skipped}</p>}
        {st.phase === 'paused' && <p className="q-help">{C.interrupted}</p>}
        {!done && st.phase !== 'paused' && hint && (
          <p className={eye ? 'q-help2' : 'q-help'}>
            {help.map((line, i) => (
              <span key={line}>
                {i > 0 && <br />}
                {line}
              </span>
            ))}
          </p>
        )}
      </div>
      {eye ? (
        <div className="grid4">
          {item.eye.choices.map((choice, i) => (
            <button key={choice} className={pickClass('cell', i, picked, right)} onPointerUp={() => answer(i)}>
              <span className="cell-n">{i + 1}</span>
              <b>{choice}</b>
              {markedRight(answered, i, right) && <em className="cell-ok">{C.rightMark}</em>}
            </button>
          ))}
        </div>
      ) : (
        <div className="half">
          {EAR_SIDES.map((side, i) => (
            <Half
              key={side}
              i={i}
              label={item.ear.type === 'two' ? item.ear.choices[i] : i === 0 ? C.earLeft : C.earRight}
              className={pickClass('half-c', side, picked, right)}
              mark={markedRight(answered, side, right)}
              onAnswer={answer}
              onReplay={replay}
            >
              {item.ear.type === 'two' ? <b className="half-n">{i + 1}</b> : <Icon name={side.toLowerCase()} size={72} strokeWidth={2.4} />}
            </Half>
          ))}
        </div>
      )}
      {done && (
        <button className="q-next" onClick={next}>
          {C.next}
        </button>
      )}
    </section>
  )
}
