import { useEffect, useRef, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api, getJson, sendJson } from '../api'
import { studyDaysText } from '../trip'
import { chosenVoice } from '../voices'
import Icon from '../components/Icon'
import TabBar from '../components/TabBar'
import { formatBuild } from '../update'

const C = VOICE_COPY.settings
const ROWS = [
  ['routes', 'route'],
  ['materials', 'file'],
  ['streak', 'calendar'],
  ['advanced', 'sliders'],
]

const PATHS = { routes: '/settings/routes', materials: '/settings/materials', streak: '/settings/streak', advanced: '/settings/advanced' }

export default function Settings({ go, onLogout, quizMode, setQuizMode }) {
  const [voices, setVoices] = useState([])
  const [voice, setVoice] = useState(null)
  // 미리 듣기 mp3는 미리 받아 둔다. 누른 순간 바로 재생해야 아이폰이 막지 않는다
  const [samples, setSamples] = useState({})
  const player = useRef(null)
  const mode = quizMode
  const [rows, setRows] = useState({ advanced: C.advancedValue })
  // 퀴즈 기본 방식은 서버에 저장한다(SPEC 9 /settings.quiz_mode_default)
  const setMode = (m) => {
    setQuizMode(m)
    sendJson('/settings', { quiz_mode_default: m }, 'PUT').catch(() => {})
  }
  useEffect(() => {
    const urls = []
    Promise.all([api('/voices'), api('/settings')])
      .then(async ([v, st]) => {
        if (!v.ok) return
        const list = await v.json()
        const cfg = st.ok ? await st.json() : null
        const saved = cfg?.voice_id ?? null
        setVoices(list)
        setVoice(chosenVoice(list, saved))
        for (const item of list) {
          if (!item.sample_url) continue
          const res = await api(item.sample_url)
          if (!res.ok) continue
          const url = URL.createObjectURL(await res.blob())
          urls.push(url)
          setSamples((m) => ({ ...m, [item.id]: url }))
        }
      })
      .catch(() => {})
    return () => {
      player.current?.pause()
      urls.forEach((u) => URL.revokeObjectURL(u))
    }
  }, [])
  const pick = (id) => {
    const before = voice
    setVoice(id)
    api('/settings', { method: 'PUT', body: JSON.stringify({ voice_id: id }) })
      .then((res) => {
        if (!res.ok) setVoice(before)
      })
      .catch(() => setVoice(before))
  }
  const preview = (id) => {
    player.current?.pause()
    player.current = new Audio(samples[id])
    player.current.play().catch(() => {})
  }
  useEffect(() => {
    getJson('/routes')
      .then((r) => setRows((v) => ({ ...v, routes: C.routesValue(r.routes.map((x) => x.name)) })))
      .catch(() => {})
    Promise.all([getJson('/settings'), getJson('/stats')])
      .then(([cfg, st]) => setRows((v) => ({ ...v, streak: C.streakValue(studyDaysText(cfg.study_days), st.freezes_left) })))
      .catch(() => {})
    // 노션을 뒤에서 가져오는 중이면 그렇게 적는다(DEC-099)
    Promise.all([getJson('/materials'), getJson('/materials/progress')])
      .then(([list, p]) => {
        const pages = list.reduce((sum, m) => sum + m.pages_total, 0)
        const busy = p.kind === 'notion' && (p.state === 'reading' || p.state === 'saving')
        setRows((r) => ({ ...r, materials: busy ? C.materialsBusy : C.materialsValue(list.length, pages) }))
      })
      .catch(() => {})
  }, [])
  return (
    <section className="screen charcoal">
      <div className="scroll">
        <div className="pad">
          <h1 className="h-28 mt-24">{C.title}</h1>
          <p className="f-label mt-32">{C.voiceLabel}</p>
          <div className="voices">
            {voices.map((v) => (
              <div key={v.id} className="voice">
                <button className={v.id === voice ? 'radio on' : 'radio'} aria-pressed={v.id === voice} onClick={() => pick(v.id)}>
                  <i />
                  {v.name}
                </button>
                <button className="pill" disabled={!samples[v.id]} onClick={() => preview(v.id)}>
                  <Icon name="play" size={12} /> {C.preview}
                </button>
              </div>
            ))}
          </div>
          <p className="f-label mt-32">{C.quizModeLabel}</p>
          <div className="qmode">
            {['ear', 'eye'].map((m) => (
              <button key={m} className={m === mode ? 'on' : ''} aria-pressed={m === mode} onClick={() => setMode(m)}>
                <b>{VOICE_COPY.modeNames[m]}</b>
                <span>{C.quizModeDesc[m]}</span>
              </button>
            ))}
          </div>
          <div className="set-list mt-24">
            {ROWS.map(([key, icon]) => (
              <button key={key} className="set-row" onClick={() => go(PATHS[key])}>
                <span className="tile s">
                  <Icon name={icon} size={20} />
                </span>
                <b>{C.rows[key]}</b>
                <span className="desc-14 r">{rows[key]}</span>
                <Icon name="chevron" size={16} />
              </button>
            ))}
          </div>
          <button className="logout" onClick={onLogout}>
            {C.logout}
          </button>
          <p className="version">{C.version(formatBuild(import.meta.env.VITE_BUILD_TIME))}</p>
        </div>
      </div>
      <TabBar current="settings" go={go} />
    </section>
  )
}
