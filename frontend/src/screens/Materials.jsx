import { useEffect, useRef, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api } from '../api'
import Icon from '../components/Icon'
import { uploadPercent, uploadProgressText, watchUploadProgress } from '../materials'

const C = VOICE_COPY.materials

// 설정 › 교재 PDF: 목록(파일명, 쪽 수)·추가·삭제 (SPEC 2.2, 8.3)
export default function Materials({ go }) {
  const [list, setList] = useState([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [pending, setPending] = useState(null) // 덮어쓸지 묻는 중인 파일
  const [progress, setProgress] = useState(null) // 올리는 중 진행(task20), 아니면 null
  const input = useRef(null)

  const load = () =>
    api('/materials')
      .then((res) => (res.ok ? res.json() : []))
      .then(setList)
      .catch(() => setMessage(C.error))

  useEffect(() => {
    load()
  }, [])

  const upload = async (file, overwrite = false) => {
    setBusy(true)
    setMessage('')
    const body = new FormData()
    body.append('file', file)
    setProgress({ state: 'idle' })
    const stopWatch = watchUploadProgress(api, setProgress)
    try {
      const res = await api(`/materials${overwrite ? '?overwrite=true' : ''}`, { method: 'POST', body })
      if (res.status === 409) setPending(file)
      else if (res.status === 400) setMessage(C.notPdf)
      else if (!res.ok) setMessage(C.error)
      else {
        const r = await res.json()
        const skipped = r.pages_skipped.length
        setMessage(skipped ? `${C.saved(r.pages_saved)} · ${C.skipped(skipped)}` : C.saved(r.pages_saved))
        await load()
      }
    } catch {
      setMessage(C.error)
    }
    stopWatch()
    setProgress(null)
    setBusy(false)
  }

  const onPick = (e) => {
    const file = e.target.files[0]
    e.target.value = '' // 같은 파일을 다시 골라도 change가 일어나게
    if (file) upload(file)
  }

  const onOverwrite = () => {
    const file = pending
    setPending(null)
    upload(file, true)
  }

  const remove = async (id) => {
    setMessage('')
    try {
      const res = await api(`/materials/${id}`, { method: 'DELETE' })
      if (!res.ok) setMessage(C.error)
    } catch {
      setMessage(C.error)
    }
    await load()
  }

  return (
    <section className="screen charcoal">
      <div className={`scroll over-cta${progress ? ' up' : ''}`}>
        <div className="pad">
          <header className="nav-head">
            <button className="back" aria-label={VOICE_COPY.common.back} onClick={() => go('/settings')}>
              <Icon name="back" />
            </button>
          </header>
          <h1 className="h-28 mt-4">{C.title}</h1>
          <p className="sub-15">{C.sub}</p>
          {message && (
            <p className="form-msg" role="status">
              {message}
            </p>
          )}
          {list.length === 0 ? (
            <p className="desc-14 mt-32">{C.empty}</p>
          ) : (
            <ul className="set-list mt-24">
              {list.map((m) => (
                <li key={m.material_id} className="set-row">
                  <span className="tile s">
                    <Icon name="file" size={20} />
                  </span>
                  <div className="row-t">
                    <b className="ellipsis">{m.file_name}</b>
                    <span>{C.pages(m.pages_total)}</span>
                  </div>
                  <button className="txt-btn" onClick={() => remove(m.material_id)}>
                    {C.remove}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <input ref={input} type="file" accept="application/pdf,.pdf" hidden onChange={onPick} />
      <div className="bottom-stack">
        {progress && (
          <div className="up-prog" role="status">
            <p className="up-text">{uploadProgressText(progress)}</p>
            <div className="mk-prog">
              <i className="mk-bar">
                <i style={{ width: `${uploadPercent(progress)}%` }} />
              </i>
              <span className="mk-pct">{uploadPercent(progress)}%</span>
            </div>
          </div>
        )}
        <button className="btn-primary wide" disabled={busy} onClick={() => input.current.click()}>
          {busy ? C.uploading : C.add}
        </button>
      </div>
      {pending && (
        <>
          <div className="scrim" onClick={() => setPending(null)} />
          <div className="sheet" role="dialog" aria-label={C.overwriteTitle}>
            <i className="grab" />
            <h2 className="h-20">{C.overwriteTitle}</h2>
            <p className="desc-14 mt-4">{C.overwriteDesc(pending.name)}</p>
            <div className="sheet-actions">
              <button className="btn-primary wide" onClick={onOverwrite}>
                {C.overwrite}
              </button>
              <button className="txt-btn" onClick={() => setPending(null)}>
                {C.cancel}
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
