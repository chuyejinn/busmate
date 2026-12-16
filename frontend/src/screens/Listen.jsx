import { useEffect, useRef, useState } from 'react'
import { APP_NAME, VOICE_COPY } from '../constants'
import { api, getJson, sendJson } from '../api'
import Icon from '../components/Icon'
import { effect, fetchAudio, hasAudio, releaseAudio, sharedAudio } from '../media'
import { askPushOnce } from '../push'
import { barOf, boardButton, moreToRide, scriptLines, scriptScroll, trackingText } from '../trip'
import { nextStop, readQuizAt, saveQuizAt } from '../quiz'
import { summaryPath } from '../summary'
import {
  PLAYABLE,
  clearPosition,
  formatTime,
  mediaInfo,
  nextLabel,
  nextRate,
  readPosition,
  readRate,
  replayTime,
  saveHeardAll,
  savePosition,
  saveRate,
} from '../player'

const C = VOICE_COPY.listen
const POLL_MS = 10000 // 나머지 구간 audio_id가 채워졌는지 다시 받는 간격
const AUDIO_WAIT_MS = 3000 // 지금 들을 구간의 목소리가 아직 없으면 이 간격으로 다시 받는다(DEC-100)
const AUDIO_WAIT_TRIES = 15 // 그래도 없으면(약 45초) 기기 음성으로 읽는다
const RESUME_MS = 3000 // 외부 끊김 뒤 다시 재생을 시도하는 간격
const POSITION_MS = 30000 // 화면이 켜져 있으면 30초마다 위치를 받는다(SPEC 5.1)
const RATE_SET_KEY = 'rateSetFor' // 피곤 모드 0.85배를 계획마다 한 번만 맞춘다
const RESUME_TRIES = 10 // 그래도 안 되면 잠금화면 재생·이어폰 톡으로 이어 듣는다(SPEC 5.4)

const loadPlan = (planId) => api(`/plans/${planId}`).then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))

const SCRIPT_HOLD_MS = 5000

export default function Listen({ go, path, quizMode, setQuizMode }) {
  const planId = path.split('/')[2]
  const audioRef = useRef(sharedAudio()) // 퀴즈 화면과 같은 요소(DEC-065)
  const [plan, setPlan] = useState(null)
  const [failed, setFailed] = useState(false)
  const [index, setIndex] = useState(-1)
  const [rate, setRate] = useState(() => readRate(localStorage))
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [speech, setSpeech] = useState(false) // 이 구간을 기기 음성(speechSynthesis)으로 읽는 중
  const [interrupted, setInterrupted] = useState(false)
  const [done, setDone] = useState(false)
  const [pos, setPos] = useState(null) // GET /plans/{id}/position
  const [candidates, setCandidates] = useState([]) // 후보 버스 2대 이상: 번호판 끝자리를 묻는다
  const [notice, setNotice] = useState(null)
  const [preparing, setPreparing] = useState(false) // 이 구간 목소리를 서버가 만드는 중
  const [oneMore, setOneMore] = useState(null) // 피곤 모드 마지막 "딱 한 문제만?"의 퀴즈 구간 번호
  const alerted = useRef(new Set()) // 구간마다 "곧 내려요"를 한 번만
  // 렌더와 상관없이 이벤트 처리기가 읽는 값. 다른 효과보다 먼저 맞춘다
  const latest = useRef({})
  useEffect(() => {
    latest.current = { plan, index, rate, speech, pos }
  })
  const want = useRef(true) // 사용자가 멈추지 않았음. 자동 재생·외부 끊김 판정에 쓴다
  const startAt = useRef(0) // 구간을 열 때 옮길 위치(새로고침 복원)
  const switching = useRef(false) // 구간을 바꾸는 중에 생기는 pause는 끊김이 아니다
  const utter = useRef(null)
  const scriptBox = useRef(null)
  const scriptTouched = useRef(0) // 글을 손으로 넘긴 때(ms)
  const tries = useRef(0)
  const retry = useRef(null)

  // 계획과 저장한 위치
  useEffect(() => {
    loadPlan(planId)
      .then((p) => {
        const pos = readPosition(localStorage, planId, p.segments)
        startAt.current = pos.time
        // 피곤 모드는 0.85배로 시작한다(SPEC 5.4). 그 뒤 사용자가 바꾼 속도는 그대로 둔다
        if (p.playback_rate && localStorage.getItem(RATE_SET_KEY) !== planId) {
          localStorage.setItem(RATE_SET_KEY, planId)
          setRate(p.playback_rate)
          saveRate(localStorage, p.playback_rate)
          latest.current.rate = p.playback_rate
        }
        setPlan(p)
        if (pos.index < 0) setDone(true)
        else setIndex(pos.index)
      })
      .catch(() => setFailed(true))
  }, [planId])

  // 나머지 구간은 서버가 재생 중에 만든다. audio_id가 생기면 mp3를 미리 받아 둔다
  useEffect(() => {
    if (!plan) return undefined
    for (const s of plan.segments) if (s.audio_id && !hasAudio(s.audio_id)) fetchAudio(s.audio_id).catch(() => {})
    if (!plan.segments.some((s) => PLAYABLE.includes(s.kind) && !s.audio_id)) return undefined
    const timer = setTimeout(() => loadPlan(planId).then(setPlan).catch(() => {}), POLL_MS)
    return () => clearTimeout(timer)
  }, [plan, planId])

  // 위치: 처음, 30초마다(화면이 켜져 있을 때), 구간이 끝날 때 받는다(SPEC 5.1).
  // 노선 없이 시간만이면 탈 버스가 없으니 듣기를 시작한 때를 탄 시각으로 삼는다
  const refreshPos = useRef(() => {})
  const replans = useRef(null)
  useEffect(() => {
    refreshPos.current = () =>
      getJson(`/plans/${planId}/position`)
        .then(async (p) => {
          if (!p.started && p.phase === 'ready' && !p.legs[0].bus_no) {
            await sendJson(`/plans/${planId}/board`, { leg: 0 })
            p = await getJson(`/plans/${planId}/position`)
          }
          // 달리는 중에 서버가 계획을 다시 맞췄으면(DEC-098) 새 계획을 받는다
          if (replans.current !== null && p.replans > replans.current) {
            setNotice(C.replanned)
            loadPlan(planId).then(setPlan).catch(() => {})
          }
          replans.current = p.replans ?? 0
          setPos(p)
          setCandidates(p.candidates)
        })
        .catch(() => {})
  })
  useEffect(() => {
    refreshPos.current()
    const timer = setInterval(() => document.visibilityState === 'visible' && refreshPos.current(), POSITION_MS)
    return () => clearInterval(timer)
  }, [planId])

  // 내릴 곳 2정거장 전: 푸시가 안 되는 기기도 알 수 있게 앱 안에서 소리(또는 진동)와 음성으로 한 번 알린다(SPEC 5.5)
  useEffect(() => {
    if (!pos?.alert || alerted.current.has(pos.leg)) return
    alerted.current.add(pos.leg)
    const method = localStorage.getItem('alertMethod') || 'sound'
    if (method !== 'vibrate') effect('dorong')
    if (method !== 'sound') navigator.vibrate?.([200, 100, 200])
    const stop = pos.legs[pos.leg].to
    if (stop && 'speechSynthesis' in window && !latest.current.speech) {
      const u = new SpeechSynthesisUtterance(C.saySoon(stop, pos.stops_left))
      u.lang = 'ko-KR'
      speechSynthesis.speak(u)
    }
  }, [pos])

  // "탔어요": 처음 탈 때와 환승 정류장에서만(SPEC 5.2). 처음 누를 때 알림 허용을 한 번 묻는다(SPEC 2.4)
  const board = (leg) => {
    askPushOnce(localStorage)
    sendJson(`/plans/${planId}/board`, { leg, segment_index: Math.max(0, latest.current.index) })
      .then((out) => {
        setCandidates(out.candidates)
        if (out.replanned) {
          setNotice(C.replanned)
          loadPlan(planId).then(setPlan).catch(() => {})
        }
        refreshPos.current()
      })
      .catch(() => {})
  }
  const confirmBus = (plateNo) => {
    setCandidates([])
    sendJson(`/plans/${planId}/board/confirm`, { plate_no: plateNo })
      .then(() => refreshPos.current())
      .catch(() => {})
  }

  // 퀴즈 구간에 닿으면 퀴즈 화면으로. 퀴즈가 끝나면 퀴즈 화면이 다음 들을 구간을 저장하고 돌아온다(DEC-064)
  const openQuiz = (seg) => {
    want.current = false
    audioRef.current.pause()
    // 같은 퀴즈 구간을 풀다 나갔으면 풀던 문제부터
    if (readQuizAt(localStorage, planId, latest.current.plan.segments).seg !== seg) saveQuizAt(localStorage, planId, seg, 0)
    go(`/trip/${planId}/quiz`)
  }

  // at: 끝낼 때 있던 구간(그 앞까지 끝냄), sec: 그 구간에서 들은 초(DEC-076). 없으면 끝까지 들었다
  const finish = (at, sec) => {
    want.current = false
    audioRef.current.pause()
    clearPosition(localStorage, planId)
    releaseAudio()
    go(summaryPath(planId, at, sec))
  }

  const advance = () => {
    if (!(latest.current.index >= 0)) return // 다 들은 뒤(또는 아직 열기 전)에 온 끝남 신호는 버린다. 처음부터 다시 틀지 않는다(DEC-100)
    const next = nextStop(latest.current.plan.segments, latest.current.index)
    refreshPos.current()
    if (next.quiz !== undefined) {
      // 피곤 모드의 마지막 한 문제는 먼저 물어본다(SPEC 3.4 "딱 한 문제만?")
      if (latest.current.plan.segments[next.quiz].optional) {
        want.current = false
        setOneMore(next.quiz)
        return
      }
      openQuiz(next.quiz)
      return
    }
    if (next.done) {
      if (moreToRide(latest.current.pos)) {
        // 갈아탈 버스가 남았으면 이동을 끝내지 않는다. "탔어요"와 하차 알림이 이어져야 한다(DEC-100)
        saveHeardAll(localStorage, planId, latest.current.plan.segments)
        setPlaying(false)
        setDone(true)
        setIndex(-1)
        return
      }
      finish() // 마지막 구간까지 들었으면 정리 카드(SPEC 7)
      return
    }
    startAt.current = 0
    setIndex(next.listen)
  }
  const onEnd = useRef(advance) // 기기 음성이 끝났을 때. 늘 이번 렌더의 advance를 부른다
  useEffect(() => {
    onEnd.current = advance
  })

  // TTS 실패·받지 못한 구간은 계획 JSON의 script를 읽는다(SPEC 5.4)
  const speak = (script) => {
    const u = new SpeechSynthesisUtterance(script)
    u.lang = 'ko-KR'
    u.rate = latest.current.rate
    u.onend = () => utter.current === u && onEnd.current()
    utter.current = u
    speechSynthesis.speak(u)
    setPlaying(true)
  }

  // 구간 열기: 받은 mp3 → 없으면 받아서 → 안 되면 기기 음성
  useEffect(() => {
    const p = latest.current.plan
    if (!p || index < 0) return undefined
    const seg = p.segments[index]
    const audio = audioRef.current
    let cancelled = false
    setSpeech(false)
    setTime(startAt.current)
    setDuration(0)
    savePosition(localStorage, planId, index, startAt.current)
    ;(async () => {
      try {
        // 서버가 아직 이 구간 목소리를 만드는 중이면 잠깐 기다린다. 바로 기기 음성으로 가면 요지만 읽고 지나간다(DEC-100)
        let audioId = seg.audio_id
        if (!audioId) setPreparing(true)
        for (let t = 0; !audioId && t < AUDIO_WAIT_TRIES; t++) {
          await new Promise((r) => setTimeout(r, AUDIO_WAIT_MS))
          if (cancelled) return
          const fresh = await loadPlan(planId).catch(() => null)
          if (cancelled) return
          if (fresh) {
            setPlan(fresh)
            latest.current.plan = fresh
            audioId = fresh.segments[index]?.audio_id
          }
        }
        setPreparing(false)
        if (!audioId) throw new Error('no audio yet')
        const url = await fetchAudio(audioId)
        if (cancelled) return
        switching.current = true
        audio.loop = false // 퀴즈 대기 배경음이 켠 반복을 끈다
        audio.src = url // 새 src는 속도를 기본값으로 되돌린다
        audio.defaultPlaybackRate = latest.current.rate
        audio.playbackRate = latest.current.rate
        switching.current = false
        if (want.current) await audio.play().catch(() => setPlaying(false))
      } catch {
        if (cancelled) return
        setSpeech(true)
        if (want.current) speak(latest.current.plan.segments[index].script)
      }
    })()
    return () => {
      cancelled = true
      setPreparing(false)
      utter.current = null
      speechSynthesis.cancel()
    }
  }, [index, planId])

  const scheduleResume = () => {
    clearTimeout(retry.current)
    if (tries.current >= RESUME_TRIES) return
    retry.current = setTimeout(() => {
      tries.current += 1
      const audio = audioRef.current
      if (want.current && audio.paused) audio.play().catch(scheduleResume)
    }, RESUME_MS)
  }

  const onPause = () => {
    setPlaying(false)
    const audio = audioRef.current
    if (!want.current || audio.ended || switching.current || !(latest.current.index >= 0)) return // 다 들은 뒤에는 저장한 "끝" 표시를 덮지 않는다
    // 사용자가 멈추지 않았는데 멈춤 = 통화·다른 앱 오디오 등 외부 끊김(SPEC 5.4)
    savePosition(localStorage, planId, latest.current.index, audio.currentTime)
    setInterrupted(true)
    scheduleResume()
  }

  const play = () => {
    want.current = true
    tries.current = 0
    setInterrupted(false)
    if (latest.current.speech) {
      if (speechSynthesis.paused) speechSynthesis.resume()
      else if (!speechSynthesis.speaking) speak(latest.current.plan.segments[latest.current.index].script)
      setPlaying(true)
      return
    }
    audioRef.current.play().catch(() => {})
  }

  const pause = () => {
    want.current = false
    clearTimeout(retry.current)
    setInterrupted(false)
    if (latest.current.speech) {
      speechSynthesis.pause()
      setPlaying(false)
      return
    }
    audioRef.current.pause()
  }

  const replay = () => {
    if (latest.current.speech) {
      // 기기 음성은 위치를 옮길 수 없어 구간 처음부터 다시 읽는다
      utter.current = null
      speechSynthesis.cancel()
      if (want.current) speak(latest.current.plan.segments[latest.current.index].script)
      return
    }
    const audio = audioRef.current
    audio.currentTime = replayTime(audio.currentTime)
  }

  const cycleRate = () => {
    const r = nextRate(rate)
    setRate(r)
    saveRate(localStorage, r)
    audioRef.current.defaultPlaybackRate = r
    audioRef.current.playbackRate = r
  }

  // 잠금화면·이어폰 조작(Media Session)
  const actions = useRef({})
  useEffect(() => {
    actions.current = { play, pause, replay }
  })
  useEffect(() => {
    if (!('mediaSession' in navigator)) return undefined
    const ms = navigator.mediaSession
    ms.setActionHandler('play', () => actions.current.play())
    ms.setActionHandler('pause', () => actions.current.pause())
    ms.setActionHandler('seekbackward', () => actions.current.replay())
    return () => ['play', 'pause', 'seekbackward'].forEach((a) => ms.setActionHandler(a, null))
  }, [])

  // 잠금화면 정보: "CNN 복습 3/5", "다음: 퀴즈"
  useEffect(() => {
    if (!('mediaSession' in navigator) || !plan || index < 0) return
    navigator.mediaSession.metadata = new MediaMetadata({ ...mediaInfo(plan.segments, index, C), album: APP_NAME })
  }, [plan, index])

  // 함께 쓰는 <audio>의 이벤트. 이 화면에 있는 동안만 받는다
  useEffect(() => {
    const audio = audioRef.current
    const on = {
      play: () => {
        setPlaying(true)
        setInterrupted(false)
      },
      pause: onPause,
      ended: advance,
      loadedmetadata: () => {
        setDuration(audio.duration)
        if (startAt.current) audio.currentTime = startAt.current
        startAt.current = 0
      },
      timeupdate: () => {
        setTime(audio.currentTime)
        if (latest.current.index >= 0) savePosition(localStorage, planId, latest.current.index, audio.currentTime)
      },
    }
    for (const [name, fn] of Object.entries(on)) audio.addEventListener(name, fn)
    return () => {
      for (const [name, fn] of Object.entries(on)) audio.removeEventListener(name, fn)
    }
  })

  // 다시 화면으로 돌아왔을 때 끊긴 상태면 한 번 더 시도
  useEffect(() => {
    const audio = audioRef.current
    want.current = true
    const onVisible = () => {
      if (document.visibilityState === 'visible' && want.current && audioRef.current.paused && !latest.current.speech) {
        audioRef.current.play().catch(() => {})
      }
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      document.removeEventListener('visibilitychange', onVisible)
      want.current = false // 화면을 떠나면 끊김 재시도를 하지 않는다
      clearTimeout(retry.current)
      audio.pause() // 함께 쓰는 <audio>라 화면을 떠날 때 멈춘다
    }
  }, [])

  // 화면을 켜 둘 때는 꺼지지 않게(Wake Lock)
  useEffect(() => {
    if (!playing || !navigator.wakeLock) return undefined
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
  }, [playing])

  const seg = plan && index >= 0 ? plan.segments[index] : null
  const label = seg && nextLabel(plan.segments, index, C)
  const nextIsQuiz = seg && plan.segments[index + 1]?.kind === 'quiz'
  const tired = plan?.condition === 'tired'
  // 눈 모드: 듣는 글을 화면에도 보여 준다(DEC-096). 피곤 모드는 버튼 2개만 두는 화면이라 빼 둔다
  const showScript = quizMode === 'eye' && !tired && Boolean(seg?.script) && seg.kind !== 'quiz'
  const onRoute = pos && pos.legs[0].bus_no // 노선으로 가는 이동만 노선 막대·정류장을 보여 준다
  const ratio = duration ? Math.min(1, time / duration) : 0
  // 읽는 위치를 따라 천천히 내려간다. 손으로 넘긴 뒤 5초 동안은 건드리지 않는다
  useEffect(() => {
    const box = scriptBox.current
    if (!box || !showScript || Date.now() - scriptTouched.current < SCRIPT_HOLD_MS) return
    box.scrollTop = scriptScroll(ratio, box.scrollHeight, box.clientHeight)
  }, [ratio, showScript, index])
  const bar = onRoute && barOf(pos)
  const leg = pos?.legs[pos.leg]
  const nextLeg = pos?.legs[pos.leg + 1]
  const waiting = onRoute && pos.phase === 'waiting'
  const boardBtn = !candidates.length && boardButton(pos)
  const playBtn = (
    <button className="c-play" aria-label={playing ? C.pause : C.play} onClick={playing ? pause : play} disabled={!seg || oneMore !== null}>
      <Icon name={playing ? 'pause' : 'play'} size={30} />
    </button>
  )
  return (
    <section className={tired ? 'screen black tired' : 'screen black'}>
      <div className="pad">
        <header className="listen-head">
          <span className="track">
            <i className="live" />
            {tired ? C.tired : trackingText(pos)}
          </span>
          {!tired && (
            <div className="seg ee">
              {['ear', 'eye'].map((m) => (
                <button key={m} className={m === quizMode ? 'on' : ''} aria-pressed={m === quizMode} onClick={() => setQuizMode(m)}>
                  {VOICE_COPY.modes[m]}
                </button>
              ))}
            </div>
          )}
        </header>
        {bar && (
          <>
            <div className="rbar">
              <i className="rb-done" style={{ width: `${bar.progress}%` }} />
              <i className="rb-dot" style={{ left: `${bar.progress}%` }} />
              {bar.gaps.map((g) => (
                <i key={g} className="rb-gap" style={{ left: `${g}%` }} />
              ))}
              <i className="rb-rest" />
            </div>
            <div className="rb-labels">
              {bar.labels.map((l, i) =>
                i === 0 ? (
                  <b key={l.left} className={l.now ? '' : 'dim'}>
                    {l.text}
                  </b>
                ) : (
                  <span key={l.left} className={l.now ? 'rb-tr b' : ''} style={{ left: `${l.left}%`, width: 'auto' }}>
                    {l.text}
                  </span>
                ),
              )}
              {bar.transfers.map((t) => (
                <span key={`t${t.left}`} className={t.now ? 'rb-tr b' : 'rb-tr'} style={{ left: `${Math.max(0, t.left - 6)}%` }}>
                  {C.transferMark[0]}
                  <br />
                  {C.transferMark[1]}
                </span>
              ))}
              <span className="rb-end">{bar.end}</span>
            </div>
          </>
        )}
        {onRoute && pos.started && !waiting && pos.phase === 'riding' && (
          <>
            <p className="eyebrow mt-40">{nextLeg ? C.transferAt : C.alightAt}</p>
            <h2 className="h-stop">{leg.to}</h2>
            {pos.stops_left != null && (
              <p className={pos.alert ? 'stops-left coral' : 'stops-left'}>
                {C.stopsLeft(pos.stops_left)}
                {pos.alert && ` · ${C.soon}`}
              </p>
            )}
            {pos.alert === 'transfer' && pos.next_bus_minutes != null && (
              <div className="arr-card">
                <span className="chip-bus">{nextLeg.bus_no}</span>
                <b>
                  {C.comesAfter(pos.next_bus_minutes)[0]}
                  <strong>{C.comesAfter(pos.next_bus_minutes)[1]}</strong>
                  {C.comesAfter(pos.next_bus_minutes)[2]}
                </b>
                <span className="desc-12">{pos.next_bus_estimated ? C.estimated : C.live}</span>
              </div>
            )}
          </>
        )}
        {waiting && (
          <>
            <p className="eyebrow mt-40">{C.waitAt(leg.to)}</p>
            <div className="arr-big">
              <span className="chip-bus xl">{nextLeg.bus_no}</span>
              <b>{C.comesIn(pos.next_bus_minutes)}</b>
            </div>
            <p className="sub-15 tw">{C.waitNote}</p>
          </>
        )}
        {onRoute && pos.phase === 'arrived' && <p className="stops-left coral mt-40">{C.arrived}</p>}
        {candidates.length > 0 && (
          <div className="ask" role="dialog" aria-label={C.plateAsk}>
            <b>{C.plateAsk}</b>
            <div className="ask-btns">
              {candidates.map((c) => (
                <button key={c.plate_no} onClick={() => confirmBus(c.plate_no)}>
                  {c.tail}
                </button>
              ))}
              <button onClick={() => confirmBus(null)}>{C.plateNone}</button>
            </div>
          </div>
        )}
        {!plan && <p className="sub-15 mt-28">{failed ? C.loadError : C.loading}</p>}
        {seg && (
          <>
            <p className={onRoute ? 'eyebrow mt-32' : 'eyebrow mt-40'}>{C.nowPlaying(index + 1, plan.segments.length)}</p>
            <h2 className="h-now">
              {VOICE_COPY.plan.legend[seg.kind]}
              <br />
              {seg.title}
            </h2>
            <div className="np-bar">
              <i style={{ width: `${duration ? Math.min(100, (time / duration) * 100) : 0}%` }} />
            </div>
            <div className="np-meta">
              <span>{preparing ? C.preparing : speech ? C.speech : `${formatTime(time)} / ${formatTime(duration)}`}</span>
              {label &&
                !tired &&
                (nextIsQuiz ? (
                  <button className="next-link" onClick={() => openQuiz(index + 1)}>
                    {C.next(label)}
                  </button>
                ) : (
                  <span>{C.next(label)}</span>
                ))}
            </div>
            {showScript && (
              <div
                ref={scriptBox}
                className={`script${onRoute ? ' route' : ''}${boardBtn ? ' with-board' : ''}`}
                aria-label={C.scriptLabel}
                onTouchStart={() => (scriptTouched.current = Date.now())}
                onWheel={() => (scriptTouched.current = Date.now())}
              >
                {scriptLines(seg.script).map((line, n) => (
                  <p key={n}>{line}</p>
                ))}
              </div>
            )}
          </>
        )}
        {oneMore !== null && (
          <div className="ask" role="dialog" aria-label={C.oneMore}>
            <b>{C.oneMore}</b>
            <div className="ask-btns">
              <button className="main" onClick={() => openQuiz(oneMore)}>
                {C.oneMoreYes}
              </button>
              <button onClick={() => finish()}>{C.oneMoreNo}</button>
            </div>
          </div>
        )}
        {notice && <p className="desc-14 mt-16">{notice}</p>}
        {interrupted && <p className="desc-14 mt-16">{C.interrupted}</p>}
        {done && <p className="desc-14 mt-16">{moreToRide(pos) ? C.doneRide(nextLeg?.bus_no) : C.done}</p>}
      </div>
      {tired ? (
        // 피곤 모드: 더 어두운 화면에 버튼 2개(멈춤 / 그만)만(SPEC 3.4)
        <div className="ctrls two">
          {playBtn}
          <button className="c-btn" onClick={() => finish(index, time)}>
            <span>{C.stopShort}</span>
          </button>
        </div>
      ) : (
        <>
          <div className={boardBtn ? 'ctrls up' : 'ctrls'}>
            <button className="c-btn" onClick={replay} disabled={!seg}>
              <Icon name="replay" size={22} />
              <span>{C.replay}</span>
            </button>
            {playBtn}
            <button className="c-btn speed" aria-label={C.speed} onClick={cycleRate}>
              {C.rate(rate)}
            </button>
          </div>
          {boardBtn && (
            <button className="btn-primary wide board" onClick={() => board(boardBtn.leg)}>
              {boardBtn.text}
            </button>
          )}
          <button className="quiet" onClick={() => (done ? finish() : finish(index, time))}>
            {C.stop}
          </button>
        </>
      )}
    </section>
  )
}
