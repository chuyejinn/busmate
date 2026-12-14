import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api } from '../api'
import Icon from '../components/Icon'

const C = VOICE_COPY.plan
// 퀴즈·듣기 타일은 코랄, 환승·정리 타일은 회색(SPEC 4.2)
const KIND = {
  quiz: { icon: 'checkCircle', coral: true },
  listen: { icon: 'headphones', coral: true },
  transfer: { icon: 'arrow', coral: false },
  summary: { icon: 'bookmark', coral: false },
  rest: { icon: 'clock', coral: false }, // 재계획으로 쉬는 구간(DEC-093)
}
const BARS = [
  ['listen', 'c'],
  ['quiz', 'w'],
  ['summary', 'g'],
  ['rest', 'd'],
]

// 막대 값: 구간 종류별 분 합계, 쉬기 = 이동 분 - 구간 합계
function barsOf(plan) {
  const bars = { listen: 0, quiz: 0, summary: 0 }
  const segments = plan.segments.filter((s) => !s.optional && s.kind !== 'rest') // 선택 한 문제·쉬는 구간은 세지 않는다
  for (const s of segments) bars[s.kind] = (bars[s.kind] ?? 0) + s.minutes
  const total = segments.reduce((n, s) => n + s.minutes, 0)
  return { total, bars: { ...bars, rest: Math.max(0, plan.minutes - total) } }
}

export default function PlanReview({ go, quizMode, path }) {
  const planId = path.split('/')[2]
  const [plan, setPlan] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    api(`/plans/${planId}`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then(setPlan)
      .catch(() => setFailed(true))
  }, [planId])

  const back = (
    <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/')}>
      <Icon name="back" />
    </button>
  )
  if (!plan) {
    return (
      <section className="screen charcoal">
        <div className="pad">
          <header className="nav-head">{back}</header>
          <p className="sub-15 mt-28">{failed ? C.loadError : C.loading}</p>
        </div>
      </section>
    )
  }

  const { total, bars } = barsOf(plan)
  return (
    <section className="screen charcoal">
      <div className="scroll over-hint-cta">
        <div className="pad">
          <header className="nav-head">
            {back}
            {plan.generated_sec != null && <span className="desc">{C.generated(Math.round(plan.generated_sec))}</span>}
          </header>
          <p className="eyebrow mt-28">{C.eyebrow}</p>
          <h1 className="h-big">{VOICE_COPY.common.duration(total)}</h1>
          <div className="tbar">
            {BARS.map(([k, cls]) => (
              <i key={k} className={cls} style={{ flex: bars[k] }} />
            ))}
          </div>
          <div className="legend">
            {BARS.map(([k, cls]) => (
              <span key={k}>
                <i className={cls} />
                {C.legend[k]}
                {k !== 'rest' && ` ${VOICE_COPY.common.minutes(bars[k])}`}
              </span>
            ))}
          </div>
          <div className="card reason">{plan.reason}</div>
          <div className="list mt-16">
            {plan.segments.map((s, i) => (
              <div key={i} className="row plan">
                <span className={KIND[s.kind].coral ? 'tile coral' : 'tile'}>
                  <Icon name={KIND[s.kind].icon} />
                </span>
                <div className="row-t">
                  <b>
                    {s.title} <span className="chip-s gray">{C.legend[s.kind]}</span>
                  </b>
                  <span>{s.source_pages.join(' · ')}</span>
                </div>
                <b className="row-r">{VOICE_COPY.common.minutes(s.minutes)}</b>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="bottom-stack">
        <p className="hint">
          {C.quizModeHint} <b>{VOICE_COPY.modeNames[quizMode]}</b> · {C.quizModeTail}
        </p>
        <button className="btn-primary" onClick={() => go(`/trip/${planId}`)}>
          {C.start}
        </button>
      </div>
    </section>
  )
}
