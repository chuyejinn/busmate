import { useState } from 'react'
import { VOICE_COPY } from '../constants'
import { getJson, sendJson } from '../api'
import { directionNote, estimateOf, routeFormOk, stopGroups, stopsOf } from '../trip'
import Icon from '../components/Icon'

const C = VOICE_COPY.routes
const WAIT = 5 // 환승 대기 기본값(서버 TRANSFER_WAIT_MINUTES와 같다)
const blank = () => ({ busNo: '', from: '', to: '', minutes: '', stops: '', found: null, stopList: null, pick: null })

// 새 노선 추가(1-4): 노선 이름, 버스마다 탈 곳·내릴 곳, 환승 버스 추가, 예상 이동 시간, 저장.
// "버스 찾기"가 되면 공공 API의 노선·정류장 ID가 붙어 내 버스 따라가기에 쓰이고, 안 되면 이름만 적어 시간 기준으로 쓴다.
export default function RouteNew({ go }) {
  const [name, setName] = useState('')
  const [direction, setDirection] = useState(() => (new Date().getHours() < 15 ? 'work' : 'home'))
  const [buses, setBuses] = useState([blank()])
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const set = (i, patch) => setBuses((list) => list.map((b, k) => (k === i ? { ...b, ...patch } : b)))

  const find = async (i) => {
    const b = buses[i]
    if (!b.busNo.trim()) return
    set(i, { found: 'loading', stopList: null })
    try {
      const { routes } = await getJson(`/bus/search?q=${encodeURIComponent(b.busNo.trim())}`)
      set(i, { found: routes.length ? routes : 'none' })
    } catch {
      set(i, { found: 'none' })
    }
  }
  const choose = async (i, r) => {
    set(i, { cityCode: r.city_code, routeId: r.route_id, route: r, found: [r], stopList: 'loading' })
    try {
      set(i, { stopList: await getJson(`/bus/${encodeURIComponent(r.route_id)}/stops?city_code=${r.city_code}`), pick: 'from' })
    } catch {
      set(i, { stopList: null })
    }
  }
  const pickStop = (i, s) => {
    const b = buses[i]
    if (b.pick === 'from') set(i, { from: s.name, fromId: s.stop_id, fromOrd: s.ord, fromTurn: s.turn, to: '', toId: null, toOrd: null, toTurn: null, pick: 'to' })
    else {
      const count = s.ord - (b.fromOrd ?? s.ord)
      set(i, { to: s.name, toId: s.stop_id, toOrd: s.ord, toTurn: s.turn, pick: null, stops: count > 0 ? String(count) : b.stops, minutes: count > 0 ? String(count * 2) : b.minutes })
    }
  }
  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      await sendJson('/routes', { name: name.trim(), type: 'bus', direction, stops: stopsOf(buses, WAIT) })
      go('/')
    } catch {
      setError(C.saveError)
      setSaving(false)
    }
  }
  const note = (b) => directionNote(b, b.route)
  const ok = routeFormOk(name, buses)
  return (
    <section className="screen charcoal">
      <div className="scroll full">
        <div className="pad">
          <header className="nav-head">
            <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => window.history.back()}>
              <Icon name="back" />
            </button>
            <h2 className="h-18">{C.title}</h2>
          </header>
          <label className="f-label mt-24" htmlFor="route-name">
            {C.name}
          </label>
          <input id="route-name" className="input" value={name} placeholder={C.namePlaceholder} onChange={(e) => setName(e.target.value)} />
          <p className="f-label mt-24">{C.direction}</p>
          <div className="seg lg">
            {Object.entries(C.directions).map(([key, label]) => (
              <button key={key} className={key === direction ? 'on' : ''} aria-pressed={key === direction} onClick={() => setDirection(key)}>
                {label}
              </button>
            ))}
          </div>
          <p className="f-label mt-24">{C.buses}</p>
          {buses.map((b, i) => (
            <div key={i} className="nr">
              <div className="nr-bus">
                <input aria-label={C.busNo} value={b.busNo} placeholder={C.busNo} inputMode="numeric" onChange={(e) => set(i, { busNo: e.target.value })} onBlur={() => !b.routeId && find(i)} />
              </div>
              <div className="nr-stops">
                <label className="stop-row">
                  <span className="desc">{C.from}</span>
                  <input value={b.from} onChange={(e) => set(i, { from: e.target.value, fromId: null, fromOrd: null, fromTurn: null })} />
                </label>
                <label className="stop-row">
                  <span className="desc">{C.to}</span>
                  <input value={b.to} onChange={(e) => set(i, { to: e.target.value, toId: null, toOrd: null, toTurn: null })} />
                </label>
                <label className="stop-row min">
                  <b>{C.minutes}</b>
                  <input value={b.minutes} inputMode="numeric" onChange={(e) => set(i, { minutes: e.target.value.replace(/\D/g, '') })} />
                </label>
                <label className="stop-row min">
                  <b>{C.stops}</b>
                  <input value={b.stops} inputMode="numeric" onChange={(e) => set(i, { stops: e.target.value.replace(/\D/g, '') })} />
                </label>
                {b.found === 'loading' && <span className="desc nr-min">{C.finding}</span>}
                {b.found === 'none' && <span className="desc nr-min">{C.findNone}</span>}
                {Array.isArray(b.found) && (
                  <div className="found">
                    {b.found.map((r) => (
                      <button key={`${r.city_code}-${r.route_id}`} className={r.route_id === b.routeId ? 'on' : ''} onClick={() => choose(i, r)}>
                        {C.found(r)}
                        {r.route_id === b.routeId && ` · ${C.linked}`}
                      </button>
                    ))}
                  </div>
                )}
                {note(b) && <p className={note(b).warn ? 'dir-note warn' : 'dir-note'}>{note(b).text}</p>}
                {Array.isArray(b.stopList) && !b.pick && (
                  <button className="txt-btn" onClick={() => set(i, { pick: 'from' })}>
                    {C.pickAgain}
                  </button>
                )}
                {Array.isArray(b.stopList) && b.pick && (
                  <div className="found stops">
                    <span className="desc">{b.pick === 'from' ? C.pickFrom : C.pickTo}</span>
                    {stopGroups(b.stopList, b.route, b.pick, b.fromOrd).map((g) => (
                      <div key={`${g.turn}-${g.stops[0].ord}`} className="found">
                        {g.label && <b className="dir-head">{g.label}</b>}
                        {g.stops.map((s) => (
                          <button key={`${s.stop_id}-${s.ord}`} onClick={() => pickStop(i, s)}>
                            {s.name}
                            {s.no && <span className="desc"> · {C.stopNo(s.no)}</span>}
                          </button>
                        ))}
                      </div>
                    ))}
                  </div>
                )}
                {i > 0 && (
                  <button className="txt-btn" onClick={() => setBuses((list) => list.filter((_, k) => k !== i))}>
                    {C.removeBus}
                  </button>
                )}
              </div>
            </div>
          ))}
          <button className="add-row" onClick={() => setBuses((list) => [...list, { ...blank(), from: list[list.length - 1].to }])}>
            <span className="dot-plus">
              <Icon name="plus" />
            </span>
            <b>{C.addBus}</b>
          </button>
          <div className="card est">
            <div>
              <span className="desc">{C.estimate}</span>
              <b className="num-22">{C.about(estimateOf(buses, WAIT))}</b>
            </div>
            <div className="r desc-12">
              {C.estimateNote(buses.length > 1 ? WAIT * (buses.length - 1) : 0)}
              <br />
              {C.estimateTail}
            </div>
          </div>
          {error && <p className="desc-14 mt-16 coral">{error}</p>}
        </div>
      </div>
      <button className="btn-primary wide bottom" disabled={!ok || saving} onClick={save}>
        {C.save}
      </button>
    </section>
  )
}
