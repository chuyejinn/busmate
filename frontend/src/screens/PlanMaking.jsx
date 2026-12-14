import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api, streamPlan } from '../api'
import { reusedPlanPath } from '../prefetch'
import Icon from '../components/Icon'

const C = VOICE_COPY.making
const CONDITIONS = VOICE_COPY.home.conditions

export default function PlanMaking({ go, planRequest }) {
  // 새로고침으로 홈 선택을 잃으면 홈 기본값으로 만든다
  const minutes = planRequest?.minutes ?? 40
  const condition = planRequest?.condition ?? 'normal'
  const routeId = planRequest?.route_id ?? null
  const topic = planRequest?.topic ?? null
  const [steps, setSteps] = useState([]) // SSE 단계 이벤트 {step, text, detail}, 자리 = step - 1
  const [planId, setPlanId] = useState(null)
  const [error, setError] = useState(null) // {error, text}
  const [attempt, setAttempt] = useState(0)
  const [kinds, setKinds] = useState(null) // 다 된 계획의 구간 종류별 분

  useEffect(() => {
    // 화면을 떠나면(취소 포함) 요청을 끊는다 → 서버가 생성을 멈추고 계획을 지운다
    const controller = new AbortController()
    let stepCount = 0
    const onEvent = (ev) => {
      const reused = reusedPlanPath(ev, stepCount)
      if (reused) {
        // 미리 만든 계획: 바로 계획 확인. 뒤로 가기로 이 화면에 돌아와 새로 만들지 않게 기록을 바꾼다
        window.location.replace(`#${reused}`)
        return
      }
      if (ev.step) {
        stepCount += 1
        setSteps((s) => {
          const next = [...s]
          next[ev.step - 1] = ev
          return next
        })
      } else if (ev.plan_id) setPlanId(ev.plan_id)
      else if (ev.error) setError(ev)
    }
    const body = { minutes, condition, ...(routeId ? { route_id: routeId } : {}), ...(topic ? { topic } : {}) }
    streamPlan(body, onEvent, controller.signal).catch((e) => {
      if (e.name !== 'AbortError') setError({ error: 'generation_failed', text: C.error })
    })
    return () => controller.abort()
  }, [minutes, condition, routeId, topic, attempt])

  useEffect(() => {
    if (planId === null) return
    api(`/plans/${planId}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((plan) => {
        if (!plan) return
        const sums = {}
        for (const s of plan.segments) if (!s.optional) sums[s.kind] = (sums[s.kind] ?? 0) + s.minutes
        setKinds(sums)
      })
      .catch(() => {})
  }, [planId])

  const retry = () => {
    setSteps([])
    setPlanId(null)
    setKinds(null)
    setError(null)
    setAttempt((a) => a + 1)
  }

  const ready = planId !== null
  const doneCount = steps.filter(Boolean).length
  const running = ready || error ? -1 : C.steps.findIndex((_, i) => !steps[i])
  const pct = ready ? 100 : Math.round((doneCount / C.steps.length) * 100)
  const stepClass = (i) => (steps[i] ? 'done' : i === running ? 'run' : 'wait')
  const conditionName = CONDITIONS.find((c) => c.key === condition)?.name

  return (
    <section className="screen charcoal">
      <div className="pad">
        <header className="app-head">
          <span className="chip-sum">{planRequest?.route_name ? C.chipRoute(planRequest.route_name, minutes) : C.chip(minutes)}</span>
          <button className="txt-btn" onClick={() => go('/')}>
            {C.cancel}
          </button>
        </header>
        <h1 className="h-24 mt-48">{error ? error.text : ready ? C.titleReady : C.titleRunning}</h1>
        <p className="sub-15">
          {kinds
            ? C.subReady(
                Object.values(kinds).reduce((a, b) => a + b, 0),
                ['listen', 'quiz', 'summary']
                  .filter((k) => kinds[k])
                  .map((k) => `${VOICE_COPY.plan.legend[k]} ${VOICE_COPY.common.minutes(kinds[k])}`),
              )
            : C.sub(minutes, conditionName)}
        </p>
        <div className="mk-prog">
          <i className="mk-bar">
            <i style={{ width: `${pct}%` }} />
          </i>
          <span className="mk-pct">{pct}%</span>
        </div>
        <ol className="steps">
          {C.steps.map((label, i) => (
            <li key={label} className={`step ${stepClass(i)}`}>
              <span className="st-dot">{steps[i] && <Icon name="check" size={14} strokeWidth={2.4} />}</span>
              <div>
                <b>{steps[i]?.text ?? label}</b>
                {steps[i]?.detail && <span>{steps[i].detail}</span>}
              </div>
            </li>
          ))}
        </ol>
      </div>
      <div className="bottom-stack">
        {error?.error === 'no_materials' ? (
          <button className="btn-primary wide" onClick={() => go('/settings/materials')}>
            {C.toMaterials}
          </button>
        ) : error ? (
          <button className="btn-primary wide" onClick={retry}>
            {C.retry}
          </button>
        ) : (
          <button className="btn-primary wide" disabled={!ready} onClick={() => go(`/plan/${planId}`)}>
            {C.view}
          </button>
        )}
      </div>
    </section>
  )
}
