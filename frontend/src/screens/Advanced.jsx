import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { getJson, sendJson } from '../api'
import Icon from '../components/Icon'

const C = VOICE_COPY.advanced

// 설정 › 고급(9-2): 알림 방식 소리 / 진동 / 둘 다(SPEC 5.5, /settings.alert_method)
export default function Advanced({ go }) {
  const [method, setMethod] = useState(() => localStorage.getItem('alertMethod') || 'sound')
  useEffect(() => {
    getJson('/settings')
      .then((cfg) => setMethod(cfg.alert_method))
      .catch(() => {})
  }, [])
  const pick = (m) => {
    const before = method
    setMethod(m)
    localStorage.setItem('alertMethod', m) // 듣기·퀴즈 화면이 바로 읽는다
    sendJson('/settings', { alert_method: m }, 'PUT').catch(() => {
      setMethod(before)
      localStorage.setItem('alertMethod', before)
    })
  }
  return (
    <section className="screen charcoal">
      <div className="pad">
        <header className="nav-head">
          <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/settings')}>
            <Icon name="back" />
          </button>
          <h2 className="h-18">{C.title}</h2>
        </header>
        <div className="card mt-24">
          <h3 className="h-16">{C.alertTitle}</h3>
          <div className="seg lg">
            {Object.entries(C.methods).map(([key, label]) => (
              <button key={key} className={key === method ? 'on' : ''} aria-pressed={key === method} onClick={() => pick(key)}>
                {label}
              </button>
            ))}
          </div>
          <p className="desc-14 lh">{C.desc}</p>
        </div>
      </div>
    </section>
  )
}
