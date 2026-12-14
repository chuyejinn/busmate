import { useEffect, useState } from 'react'
import { APP_NAME, VOICE_COPY } from '../constants'
import { api, getJson } from '../api'
import { prefetchNote, watchPrefetch } from '../prefetch'
import { choiceMinutes, dateText, defaultChoice, directionOf, recentRow, ticketOf, weekBars } from '../trip'
import Icon from '../components/Icon'
import TabBar from '../components/TabBar'
import RouteSheet from '../components/RouteSheet'

const C = VOICE_COPY.home
const DEFAULT_CONDITION = 'normal'
const LAST_MINUTES_KEY = 'timeOnlyMinutes'
const TICK_MS = 30000 // 티켓의 "지금" 시각을 다시 그리는 간격

export default function Home({ go, setPlanRequest }) {
  const [condition, setCondition] = useState(DEFAULT_CONDITION)
  const [prefetch, setPrefetch] = useState(null) // {plan_id, ready, building}
  const [stats, setStats] = useState(null)
  const [routes, setRoutes] = useState(null) // {routes, time_only}
  const [picked, setPicked] = useState(null) // 시트에서 고른 이동. 이번 이동에만 적용한다(SPEC 3.2)
  const [sheet, setSheet] = useState(false)
  const [units, setUnits] = useState([])
  const [topic, setTopic] = useState(null) // 공부할 단원. null이면 에이전트가 알아서(SPEC 3.3)
  const [suggestOff, setSuggestOff] = useState(false)
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    getJson('/stats').then(setStats).catch(() => {})
    getJson('/routes').then(setRoutes).catch(() => setRoutes({ routes: [], time_only: [20, 40, 60, 90] }))
    getJson('/materials')
      .then((list) => setUnits([...new Set(list.flatMap((m) => m.units))]))
      .catch(() => {})
    const timer = setInterval(() => setNow(new Date()), TICK_MS)
    return () => clearInterval(timer)
  }, [])

  const choice = picked ?? (routes ? defaultChoice(routes.routes, Number(localStorage.getItem(LAST_MINUTES_KEY))) : null)
  const routeId = choice?.kind === 'route' ? choice.route.id : null
  // 홈에 들어올 때(와 노선을 바꿀 때) 기본 컨디션으로 계획을 뒤에서 미리 만든다(SPEC 4.1, DEC-020)
  useEffect(() => {
    if (!routes) return undefined
    return watchPrefetch(api, DEFAULT_CONDITION, setPrefetch, undefined, routeId)
  }, [routes, routeId])

  const note = prefetchNote(prefetch, condition, DEFAULT_CONDITION)
  const ticket = choice && ticketOf(choice, now)
  const mode = stats?.mode ?? (now.getHours() < 15 ? 'morning' : 'evening')
  const modeName = stats?.mode_name ?? ''
  const streak = stats?.streak ?? 0
  const bars = stats ? weekBars(stats.week) : []
  const start = (c = choice) => {
    if (!c) return
    if (c.kind === 'time') localStorage.setItem(LAST_MINUTES_KEY, String(c.minutes))
    setPlanRequest({
      minutes: choiceMinutes(c),
      condition,
      route_id: c.kind === 'route' ? c.route.id : null,
      route_name: c.kind === 'route' ? c.route.name : null,
      topic: condition === 'tired' ? null : topic,
    })
    go('/plan/making')
  }
  return (
    <section className="screen charcoal">
      <div className="scroll">
        <div className="pad home-fold">
          <header className="app-head">
            <span className="logo">{APP_NAME}</span>
            <span className="chip-d">{VOICE_COPY.common.streak(streak)}</span>
          </header>
          <p className="eyebrow mt-36">
            {dateText(now)}
            {modeName && ` · ${modeName}`}
          </p>
          <h1 className="h-hero">
            {C.greetingLead(choice ? directionOf(choice, mode) : C.directions[mode === 'morning' ? 'work' : 'home'])}
            <br />
            <span className="coral">{VOICE_COPY.common.minutes(ticket?.minutes ?? 0)}</span> {C.greetingTail}
          </h1>
          {ticket ? (
            <button className="ticket" onClick={() => setSheet(true)}>
              <div className="t-col">
                <b className="t-time">{ticket.departTime}</b>
                <span className="t-sub">
                  {ticket.departStop} {C.depart}
                </span>
              </div>
              <div className="t-mid">
                <i className="t-line" />
                {ticket.buses.map((b) => (
                  <span key={b} className="chip-bus">
                    {b}
                  </span>
                ))}
                <i className="t-line" />
              </div>
              <div className="t-col r">
                <b className="t-time">{ticket.arriveTime}</b>
                <span className="t-sub">
                  {ticket.arriveStop} {C.arrive} <Icon name="chevron" size={12} strokeWidth={2} />
                </span>
              </div>
            </button>
          ) : (
            <div className="ticket empty">{C.ticketEmpty}</div>
          )}
          {stats?.suggest_tired && condition !== 'tired' && !suggestOff && (
            <div className="suggest" role="status">
              <b>{C.suggestTired}</b>
              <button
                onClick={() => {
                  setCondition('tired')
                  setSuggestOff(true)
                }}
              >
                {C.suggestYes}
              </button>
            </div>
          )}
          <h3 className="sec-label mt-40">{C.conditionTitle}</h3>
          <div className="cond">
            {C.conditions.map((c) => (
              <button
                key={c.key}
                className={c.key === condition ? 'cond-card on' : 'cond-card'}
                aria-pressed={c.key === condition}
                onClick={() => setCondition(c.key)}
              >
                <Icon name="battery" level={c.level} size={20} />
                <b>{c.name}</b>
                <span>{c.desc}</span>
              </button>
            ))}
          </div>
          {condition !== 'tired' && units.length > 0 && (
            <>
              <h3 className="sec-label mt-24">{C.topicTitle}</h3>
              <div className="topic-row">
                {[null, ...units].map((u) => (
                  <button key={u ?? 'auto'} className={u === topic ? 'on' : ''} aria-pressed={u === topic} onClick={() => setTopic(u)}>
                    {u ?? C.topicAuto}
                  </button>
                ))}
              </div>
            </>
          )}
          <div className="home-go">
            <button className="btn-primary home-cta" disabled={!choice} onClick={() => start()}>
              {C.start}
            </button>
            <p className="hint home-hint">{C.hint}</p>
            {note && (
              <p className="home-prefetch" role="status">
                {note}
              </p>
            )}
          </div>
        </div>
        <div className="pad below">
          <div className="app-head">
            <span className="h-sec">{C.weekTitle}</span>
            <span className="chip-d">{VOICE_COPY.common.streak(streak)}</span>
          </div>
          <div className="card week">
            <div className="wk-bars">
              {bars.map((b) => (
                <div key={b.label} className="wk-col">
                  <span className={b.kind === 'today' ? 'wk-val coral' : 'wk-val'}>{b.value}</span>
                  <i className={`wk-bar ${b.kind}`} style={b.height ? { height: `${b.height}px` } : undefined} />
                  <span className={b.today ? 'wk-d b' : 'wk-d'}>{b.label}</span>
                </div>
              ))}
            </div>
            <div className="wk-sum">
              <div>
                <span className="desc">{C.weekStudy}</span>
                <b className="num-22">{VOICE_COPY.common.duration(stats?.week_minutes ?? 0)}</b>
              </div>
              <div>
                <span className="desc">{C.weekAccuracy}</span>
                <b className="num-22">{stats?.week_accuracy != null ? `${stats.week_accuracy}%` : VOICE_COPY.summary.empty}</b>
              </div>
            </div>
          </div>
          <h2 className="h-sec mt-40">{C.recentTitle}</h2>
          {stats && stats.recent.length === 0 && <p className="desc-14 mt-16">{C.recentEmpty}</p>}
          <div className="list">
            {(stats?.recent ?? []).map((item, i) => {
              const row = recentRow(item, stats.today)
              return (
                <button key={item.plan_id} className="row btn" onClick={() => go(`/summary/${item.plan_id}`)}>
                  <span className={i === 0 && item.date === stats.today ? 'tile coral' : 'tile'}>
                    <Icon name={item.answered ? 'checkCircle' : 'headphones'} />
                  </span>
                  <div className="row-t">
                    <b>{row.title}</b>
                    <span>{row.sub}</span>
                  </div>
                  <b className="row-r">{row.minutes}</b>
                </button>
              )
            })}
          </div>
        </div>
      </div>
      <TabBar current="home" go={go} />
      {sheet && routes && choice && (
        <RouteSheet
          routes={routes}
          choice={choice}
          go={go}
          onClose={() => setSheet(false)}
          onPick={(c) => setPicked(c)}
          onStart={(c) => {
            setPicked(c)
            setSheet(false)
            start(c)
          }}
        />
      )}
    </section>
  )
}
