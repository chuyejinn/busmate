import { useState } from 'react'
import { VOICE_COPY } from '../constants'
import Icon from './Icon'

const C = VOICE_COPY.sheet
const TYPE_KEY = 'routeType' // 버스/지하철 마지막 선택을 기억한다(SPEC 3.2)

// 노선 선택 시트(1-3): 출근 / 퇴근 / 다른 노선 / 노선 없이 시간만 / 새 노선 추가
export default function RouteSheet({ routes, choice, go, onClose, onPick, onStart }) {
  const [type, setType] = useState(() => (localStorage.getItem(TYPE_KEY) === 'subway' ? 'subway' : 'bus'))
  const [sel, setSel] = useState(choice)
  const list = routes.routes.filter((r) => r.type === type)
  const auto = routes.routes.find((r) => r.default)
  const pick = (c) => {
    setSel(c)
    onPick(c)
  }
  const isRoute = (r) => sel.kind === 'route' && sel.route.id === r.id
  const dirs = VOICE_COPY.home.directions
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <div className="sheet tall" role="dialog" aria-label={C.title}>
        <i className="grab" />
        <div className="sheet-head">
          <h2 className="h-sec">{C.title}</h2>
          <div className="seg sm">
            {['bus', 'subway'].map((t) => (
              <button
                key={t}
                className={t === type ? 'on' : ''}
                aria-pressed={t === type}
                onClick={() => {
                  setType(t)
                  localStorage.setItem(TYPE_KEY, t)
                }}
              >
                {C.types[t]}
              </button>
            ))}
          </div>
        </div>
        <p className="desc-14">{auto ? C.auto(auto.name) : C.none}</p>
        <div className="opts">
          {list.map((r) => (
            <button key={r.id} className={isRoute(r) ? 'opt on' : 'opt'} aria-pressed={isRoute(r)} onClick={() => pick({ kind: 'route', route: r })}>
              <span className="tile">
                <Icon name={r.direction === 'home' ? 'home' : 'route'} />
              </span>
              <div className="row-t">
                <b>{r.name}</b>
                <span>{C.routeDesc(r.from, r.to, r.buses, r.minutes)}</span>
              </div>
              <span className="opt-check">
                <Icon name="check" />
              </span>
            </button>
          ))}
          <button
            className={sel.kind === 'time' ? 'opt on' : 'opt'}
            aria-pressed={sel.kind === 'time'}
            onClick={() => pick({ kind: 'time', minutes: sel.kind === 'time' ? sel.minutes : routes.time_only[1] })}
          >
            <span className="tile">
              <Icon name="clock" />
            </span>
            <div className="row-t">
              <b>{C.timeOnly}</b>
              <span>{C.timeOnlyDesc}</span>
            </div>
            <span className="opt-check">
              <Icon name="check" />
            </span>
          </button>
          {sel.kind === 'time' && (
            <div className="time-chips">
              {routes.time_only.map((m) => (
                <button key={m} className={m === sel.minutes ? 'on' : ''} aria-pressed={m === sel.minutes} onClick={() => pick({ kind: 'time', minutes: m })}>
                  {VOICE_COPY.common.minutes(m)}
                </button>
              ))}
            </div>
          )}
          <button className="opt add" onClick={() => go('/routes/new')}>
            <span className="tile dashed">
              <Icon name="plus" />
            </span>
            <div className="row-t">
              <b>{C.add}</b>
            </div>
          </button>
        </div>
        <button className="btn-primary wide" onClick={() => onStart(sel)}>
          {sel.kind === 'time' ? C.goTime(sel.minutes) : C.go(sel.route.direction === 'other' ? sel.route.name : dirs[sel.route.direction])}
        </button>
      </div>
    </>
  )
}
