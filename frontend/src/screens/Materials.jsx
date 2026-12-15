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
  const [notion, setNotion] = useState(null) // 노션 주소를 적는 중이면 글자, 아니면 null(DEC-099)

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

  // 노션 가져오기는 서버가 뒤에서 돈다(DEC-099). 끝날 때까지 진행을 묻고, 끝나면 결과를 보여 준다
  const followNotion = async () => {
    setBusy(true)
    const end = await new Promise((resolve) => {
      const stop = watchUploadProgress(api, (p) => {
        if (p.state !== 'reading' && p.state !== 'saving') {
          stop()
          resolve(p) // idle이면 서버가 도중에 다시 켜졌다
        } else setProgress({ ...p, notion: true })
      })
    })
    if (end.state === 'done') {
      setMessage(end.truncated ? `${C.notionSaved(end.file_name, end.pages_saved)} · ${C.notionTruncated}` : C.notionSaved(end.file_name, end.pages_saved))
      await load()
    } else setMessage(C.notionErrors[end.error] || C.notionFailed(end.error || end.state))
    setProgress(null)
    setBusy(false)
  }

  // 가져오는 중에 화면을 나갔다 와도 이어서 보여 준다
  useEffect(() => {
    api('/materials/progress')
      .then((res) => (res.ok ? res.json() : null))
      .then((p) => p?.kind === 'notion' && (p.state === 'reading' || p.state === 'saving') && followNotion())
      .catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const importNotion = async () => {
    const link = notion.trim()
    if (!link) return
    setNotion(null)
    setBusy(true)
    setMessage('')
    setProgress({ state: 'reading', notion: true })
    try {
      const res = await api('/materials/notion', { method: 'POST', body: JSON.stringify({ link }) })
      const r = await res.json().catch(() => ({}))
      if (res.ok) return followNotion()
      setMessage(C.notionErrors[r.detail] || C.notionFailed(typeof r.detail === 'string' ? r.detail : res.status))
    } catch {
      setMessage(C.error)
    }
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
      <div className={`scroll over-cta more${progress ? ' up' : ''}`}>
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
        <button className="btn-primary line wide" disabled={busy} onClick={() => setNotion('')}>
          {C.notion}
        </button>
      </div>
      {notion !== null && (
        <>
          <div className="scrim" onClick={() => setNotion(null)} />
          <div className="sheet" role="dialog" aria-label={C.notionTitle}>
            <i className="grab" />
            <h2 className="h-20">{C.notionTitle}</h2>
            <p className="desc-14 mt-4">{C.notionDesc}</p>
            <input className="input mt-16" type="url" inputMode="url" autoFocus placeholder={C.notionPlaceholder} value={notion} onChange={(e) => setNotion(e.target.value)} />
            <div className="sheet-actions">
              <button className="btn-primary wide" disabled={!notion.trim()} onClick={importNotion}>
                {C.notionGo}
              </button>
              <button className="txt-btn" onClick={() => setNotion(null)}>
                {C.cancel}
              </button>
            </div>
          </div>
        </>
      )}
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
