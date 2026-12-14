import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { getJson, sendJson } from '../api'
import { enablePush } from '../push'
import Icon from '../components/Icon'

const C = VOICE_COPY.streak
const DEFAULT_REMINDER = '18:30'

// 설정 › 연속 기록(9-1): 큰 D+N과 남은 보호권, 공부하는 날 7칸, 공휴일은 쉬는 날로, 저녁 알림, 인정 기준 안내
export default function Streak({ go }) {
  const [cfg, setCfg] = useState(null)
  const [stats, setStats] = useState(null)
  const [failed, setFailed] = useState(false)
  const [pushNote, setPushNote] = useState(false)

  const loadStats = () => getJson('/stats').then(setStats)
  useEffect(() => {
    Promise.all([getJson('/settings').then(setCfg), loadStats()]).catch(() => setFailed(true))
  }, [])
  // 바꾼 칸만 저장하고, 공부하는 날·공휴일이 바뀌면 D+N을 다시 받는다
  const save = (patch) => {
    const before = cfg
    setCfg({ ...cfg, ...patch })
    sendJson('/settings', patch, 'PUT')
      .then((saved) => {
        setCfg(saved)
        return loadStats()
      })
      .catch(() => setCfg(before))
  }
  const toggleDay = (d) => {
    const days = cfg.study_days.includes(d) ? cfg.study_days.filter((x) => x !== d) : [...cfg.study_days, d]
    save({ study_days: days.sort((a, b) => a - b) })
  }
  const toggleReminder = async () => {
    if (cfg.evening_reminder) return save({ evening_reminder: null })
    save({ evening_reminder: DEFAULT_REMINDER })
    setPushNote((await enablePush()) !== 'on') // 누른 순간에 알림 허용을 묻는다
    return undefined
  }
  return (
    <section className="screen charcoal">
      <div className="scroll full">
        <div className="pad">
          <header className="nav-head">
            <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/settings')}>
              <Icon name="back" />
            </button>
            <h2 className="h-18">{C.title}</h2>
          </header>
          {failed && <p className="desc-14 mt-24">{C.loadError}</p>}
          {cfg && stats && (
            <>
              <div className="card streak mt-24">
                <div>
                  <b className="d-big">{VOICE_COPY.common.streak(stats.streak)}</b>
                  <span className="desc-14">{C.desc(stats.streak)}</span>
                </div>
                <div className="r">
                  <span className="desc-14">{C.freezes}</span>
                  <div className="shields" aria-label={`${C.freezes} ${stats.freezes_left}`}>
                    {Array.from({ length: stats.freezes_left }, (_, i) => (
                      <span key={i}>
                        <Icon name="shield" size={18} />
                      </span>
                    ))}
                  </div>
                  {stats.freezes_left === 0 && <span className="desc-12">{C.freezesNone}</span>}
                </div>
              </div>
              <div className="card mt-12">
                <h3 className="h-16">{C.daysTitle}</h3>
                <div className="days">
                  {VOICE_COPY.settings.dayNames.map((name, i) => {
                    const on = cfg.study_days.includes(i + 1)
                    return (
                      <button key={name} className={on ? 'day on' : 'day'} aria-pressed={on} onClick={() => toggleDay(i + 1)}>
                        {name}
                      </button>
                    )
                  })}
                </div>
                <p className="desc-14">{C.daysDesc}</p>
              </div>
              <div className="card mt-12 tg">
                <div className="tg-row">
                  <div>
                    <b>{C.holidays}</b>
                    <span className="desc-14">{C.holidaysDesc}</span>
                  </div>
                  <button
                    className={cfg.holidays_off ? 'switch on' : 'switch'}
                    role="switch"
                    aria-checked={cfg.holidays_off}
                    aria-label={C.holidays}
                    onClick={() => save({ holidays_off: !cfg.holidays_off })}
                  >
                    <i />
                  </button>
                </div>
                <div className="tg-row">
                  <div>
                    <b>{C.reminder}</b>
                    <span className="desc-14">{C.reminderDesc(C.reminderTime(cfg.evening_reminder ?? DEFAULT_REMINDER))}</span>
                  </div>
                  <button
                    className={cfg.evening_reminder ? 'switch on' : 'switch'}
                    role="switch"
                    aria-checked={Boolean(cfg.evening_reminder)}
                    aria-label={C.reminder}
                    onClick={toggleReminder}
                  >
                    <i />
                  </button>
                </div>
              </div>
              {pushNote && <p className="desc-14 mt-16">{C.pushOff}</p>}
              <p className="desc-14 mt-24 lh">
                {C.rules[0]}
                <br />
                {C.rules[1]}
              </p>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
