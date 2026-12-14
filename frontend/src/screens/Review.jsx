import { useEffect, useRef, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { getJson, sendJson } from '../api'
import { effect, fetchAudio } from '../media'
import { EAR_SIDES, spokenText } from '../quiz'
import Icon from '../components/Icon'

const C = VOICE_COPY.wrong

// 오답 다시 풀기(SPEC 8.2): /wrong/review = 한 번에 다시 풀기, /wrong/retry/{id} = 개념 하나 지금 다시 풀기.
// 틀렸던 문제 그대로 다시 낸다. 귀 모드는 문제를 읽어 주고 O/X(2지선다) 두 칸, 눈 모드는 4지선다(DEC-094)
export default function Review({ go, path, quizMode, setQuizMode }) {
  const one = path.startsWith('/wrong/retry/') ? Number(path.split('/')[3]) : null
  const [items, setItems] = useState(null)
  const [n, setN] = useState(0)
  const [result, setResult] = useState(null) // POST 응답 + picked
  const [right, setRight] = useState(0)
  const [failed, setFailed] = useState(false)
  const player = useRef(null)

  useEffect(() => {
    const load = one ? getJson(`/wrong-concepts/${one}`).then((d) => (d.item ? [d] : [])) : getJson('/wrong-concepts/review').then((d) => d.items)
    load.then(setItems).catch(() => setFailed(true))
    return () => {
      player.current?.pause()
      window.speechSynthesis?.cancel()
    }
  }, [one])

  const cur = items?.[n]
  const mode = quizMode
  // 귀 모드: 문제를 소리로 읽는다(mp3 → 없으면 기기 음성)
  useEffect(() => {
    if (!cur || mode !== 'ear' || result) return undefined
    let cancelled = false
    const speak = () => {
      const u = new SpeechSynthesisUtterance(spokenText(cur.item, 'ear'))
      u.lang = 'ko-KR'
      window.speechSynthesis?.speak(u)
    }
    ;(async () => {
      try {
        if (!cur.item.ear.audio_id) throw new Error('no audio')
        const url = await fetchAudio(cur.item.ear.audio_id)
        if (cancelled) return
        player.current = new Audio(url)
        await player.current.play()
      } catch {
        if (!cancelled) speak()
      }
    })()
    return () => {
      cancelled = true
      player.current?.pause()
      window.speechSynthesis?.cancel()
    }
  }, [cur, mode, result])

  const answer = (value) => {
    if (result) return
    sendJson(`/wrong-concepts/${cur.id}/answers`, { mode, answer: value, input: 'tap' })
      .then((out) => {
        effect(out.correct ? 'ding' : 'dung')
        if (out.correct) setRight((r) => r + 1)
        setResult({ ...out, picked: value })
      })
      .catch(() => setFailed(true))
  }
  const next = () => {
    setResult(null)
    setN((i) => i + 1)
  }

  const back = (
    <header className="nav-head sp">
      <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/wrong')}>
        <Icon name="back" />
      </button>
      <div className="seg ee">
        {['ear', 'eye'].map((m) => (
          <button key={m} className={m === mode ? 'on' : ''} aria-pressed={m === mode} disabled={Boolean(result)} onClick={() => setQuizMode(m)}>
            {VOICE_COPY.modes[m]}
          </button>
        ))}
      </div>
    </header>
  )
  if (!items || !cur) {
    const finished = items && n >= items.length && items.length > 0
    return (
      <section className="screen charcoal">
        <div className="pad">
          {back}
          <h1 className="h-24 mt-48">{finished ? C.reviewDone(right, items.length) : failed ? C.loadError : items ? C.reviewEmpty : C.loading}</h1>
          {finished && <p className="sub-15">{C.reviewDoneSub}</p>}
        </div>
        <div className="bottom-stack">
          <button className="btn-primary wide" onClick={() => go('/wrong')}>
            {C.finish}
          </button>
        </div>
      </section>
    )
  }
  const item = cur.item
  const ear = item.ear
  const choices = mode === 'eye' ? item.eye.choices.map((text, i) => ({ value: i, text })) : EAR_SIDES.map((side, i) => ({ value: side, text: ear.type === 'ox' ? side : ear.choices[i] }))
  const rightText = result && (mode === 'eye' ? item.eye.choices[result.answer] : ear.type === 'ox' ? result.answer : ear.choices[EAR_SIDES.indexOf(result.answer)])
  return (
    <section className="screen charcoal">
      <div className="scroll full">
        <div className="pad">
          {back}
          <p className="eyebrow mt-28">
            {C.reviewTitle(n + 1, items.length)} · {cur.concept}
          </p>
          <h2 className="rv-q">{item[mode].question}</h2>
          <div className={mode === 'ear' ? 'rv-choices two' : 'rv-choices'}>
            {choices.map((c) => (
              <button
                key={c.value}
                className={result ? (c.value === result.answer ? 'right' : c.value === result.picked ? 'picked' : '') : ''}
                disabled={Boolean(result)}
                onClick={() => answer(c.value)}
              >
                {c.text}
              </button>
            ))}
          </div>
          {result && (
            <div className="rv-result">
              <b className={result.correct ? 'coral' : ''}>{result.correct ? C.correct : C.incorrect(rightText)}</b>
              <p className="desc-14 mt-4">{result.explanation}</p>
              <p className="desc-12 mt-16">{C.streakNow(result.correct_streak)}</p>
            </div>
          )}
        </div>
      </div>
      {result && (
        <button className="btn-primary wide bottom" onClick={next}>
          {n + 1 < items.length ? C.next : C.finish}
        </button>
      )}
    </section>
  )
}
