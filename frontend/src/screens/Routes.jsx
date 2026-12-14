import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api, getJson } from '../api'
import Icon from '../components/Icon'

const C = VOICE_COPY.routes

// 설정 › 내 노선: 등록한 노선 보기·삭제, 새 노선 추가
export default function Routes({ go }) {
  const [routes, setRoutes] = useState(null)
  const load = () =>
    getJson('/routes')
      .then((r) => setRoutes(r.routes))
      .catch(() => setRoutes([]))
  useEffect(() => {
    load()
  }, [])
  const remove = (id) => api(`/routes/${id}`, { method: 'DELETE' }).then(load).catch(() => {})
  return (
    <section className="screen charcoal">
      <div className="scroll full">
        <div className="pad">
          <header className="nav-head">
            <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/settings')}>
              <Icon name="back" />
            </button>
            <h2 className="h-18">{C.listTitle}</h2>
          </header>
          {routes?.length === 0 && <p className="desc-14 mt-24">{C.listEmpty}</p>}
          <div className="mt-16">
            {(routes ?? []).map((r) => (
              <div key={r.id} className="route-item">
                <div className="row-t">
                  <b>
                    {r.name}
                    {r.buses.map((b) => (
                      <span key={b} className="chip-bus">
                        {b}
                      </span>
                    ))}
                  </b>
                  <span>{C.summary(r)}</span>
                </div>
                <button className="txt-btn" onClick={() => remove(r.id)}>
                  {C.remove}
                </button>
              </div>
            ))}
          </div>
          <button className="add-row" onClick={() => go('/routes/new')}>
            <span className="dot-plus">
              <Icon name="plus" />
            </span>
            <b>{VOICE_COPY.sheet.add}</b>
          </button>
        </div>
      </div>
    </section>
  )
}
