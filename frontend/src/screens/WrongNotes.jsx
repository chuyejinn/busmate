import { useEffect, useRef, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { getJson } from '../api'
import { fetchAudio } from '../media'
import { dateLabel, sourceText } from '../summary'
import Icon from '../components/Icon'
import TabBar from '../components/TabBar'

const C = VOICE_COPY.wrong

export default function WrongNotes({ go }) {
  const [concepts, setConcepts] = useState(null)
  const [failed, setFailed] = useState(false)
  const [review, setReview] = useState(null) // 한 번에 다시 풀기: {count, minutes}
  const [open, setOpen] = useState(null) // 시트를 연 개념
  const [detail, setDetail] = useState(null) // GET /wrong-concepts/{id}
  const [view, setView] = useState(null) // 시트 안에서 펼친 것: 'wrong' | 'pages' | 'explain'
  const player = useRef(null)

  useEffect(() => {
    getJson('/wrong-concepts')
      .then(setConcepts)
      .catch(() => setFailed(true))
    getJson('/wrong-concepts/review')
      .then(setReview)
      .catch(() => {})
    return () => {
      player.current?.pause()
      window.speechSynthesis?.cancel()
    }
  }, [])

  const openSheet = (c) => {
    setOpen(c)
    setDetail(null)
    setView(null)
    getJson(`/wrong-concepts/${c.id}`)
      .then(setDetail)
      .catch(() => setDetail({ item: null, pages: [], wrong: null }))
  }
  const close = () => {
    player.current?.pause()
    window.speechSynthesis?.cancel()
    setOpen(null)
  }
  // 해설 다시 듣기: 서버 mp3가 있으면 그것, 없으면 기기 음성(SPEC 5.4)
  const replay = async () => {
    setView('explain')
    const item = detail?.item
    if (!item) return
    player.current?.pause()
    window.speechSynthesis?.cancel()
    try {
      if (!item.explanation_audio_id) throw new Error('no audio')
      player.current = new Audio(await fetchAudio(item.explanation_audio_id))
      await player.current.play()
    } catch {
      const u = new SpeechSynthesisUtterance(item.explanation)
      u.lang = 'ko-KR'
      window.speechSynthesis?.speak(u)
    }
  }
  const noItem = detail && !detail.item

  return (
    <section className="screen charcoal">
      <div className="scroll">
        <div className="pad">
          <h1 className="h-28 mt-24">{C.title}</h1>
          {!concepts ? (
            <p className="desc-14 mt-4">{failed ? C.loadError : C.loading}</p>
          ) : concepts.length === 0 ? (
            <p className="desc-14 mt-4">{C.empty}</p>
          ) : (
            <>
              <p className="desc-14 mt-4">{C.sub(concepts.length)}</p>
              {review?.count > 0 && (
                <button className="card redo mt-24" onClick={() => go('/wrong/review')}>
                  <span className="tile coral">
                    <Icon name="replay" />
                  </span>
                  <div className="row-t">
                    <b>{C.redo}</b>
                    <span>{C.redoDesc(review.count, review.minutes)}</span>
                  </div>
                  <Icon name="chevron" size={16} />
                </button>
              )}
              <div className="wlist">
                {concepts.map((c) => (
                  <button key={c.id} className="wrong" onClick={() => openSheet(c)}>
                    <div>
                      <b>{c.concept}</b>
                      <span>
                        {sourceText(c.source_pages)} · {dateLabel(c.wrong_at)}
                      </span>
                    </div>
                    <div className="wr-r">
                      <span className="dots">
                        {[0, 1].map((i) => (
                          <i key={i} className={i < c.correct_streak ? 'on' : ''} />
                        ))}
                      </span>
                      <span className="desc-12">{C.streak(c.correct_streak)}</span>
                    </div>
                  </button>
                ))}
              </div>
              <p className="desc-14 mt-24">{C.footer}</p>
            </>
          )}
        </div>
      </div>
      <TabBar current="wrong" go={go} />
      {open && (
        <>
          <div className="scrim" onClick={close} />
          <div className="sheet sm tall" role="dialog" aria-label={open.concept}>
            <i className="grab" />
            <h2 className="h-sec">{open.concept}</h2>
            <p className="desc-14">{C.sheetSub(sourceText(open.source_pages), open.correct_streak)}</p>
            <div className="opts">
              <button className={view === 'explain' ? 'opt on' : 'opt'} onClick={replay} disabled={!detail}>
                <span className="tile">
                  <Icon name="headphones" />
                </span>
                <div className="row-t">
                  <b>{C.replay}</b>
                </div>
              </button>
              <button className={view === 'wrong' ? 'opt on' : 'opt'} onClick={() => setView('wrong')} disabled={!detail}>
                <span className="tile">
                  <Icon name="note" />
                </span>
                <div className="row-t">
                  <b>{C.showWrong}</b>
                </div>
              </button>
              <button className={view === 'pages' ? 'opt on' : 'opt'} onClick={() => setView('pages')} disabled={!detail}>
                <span className="tile">
                  <Icon name="book" />
                </span>
                <div className="row-t">
                  <b>{C.showPages}</b>
                </div>
              </button>
              <button className="opt" onClick={() => go(`/wrong/retry/${open.id}`)} disabled={!detail || noItem}>
                <span className="tile coral">
                  <Icon name="checkCircle" />
                </span>
                <div className="row-t">
                  <b>{C.retry}</b>
                  <span>{C.retryDesc}</span>
                </div>
              </button>
            </div>
            {view === 'explain' && <p className="desc-14 block">{noItem ? C.noItem : detail.item.explanation}</p>}
            {view === 'wrong' &&
              (detail.wrong ? (
                <p className="desc-14 block">
                  {detail.wrong.question}
                  {'\n'}
                  {detail.wrong.my_answer === null ? C.skippedAnswer : C.myAnswer(detail.wrong.my_answer)}
                  {'\n'}
                  {C.rightAnswer(detail.wrong.answer)}
                </p>
              ) : (
                <p className="desc-14 block">{C.noItem}</p>
              ))}
            {view === 'pages' &&
              (detail.pages.length ? (
                detail.pages.map((p) => (
                  <p key={`${p.file_name}-${p.page}`} className="desc-14 block">
                    <b>{C.page(p.file_name, p.page)}</b>
                    {'\n'}
                    {p.text}
                  </p>
                ))
              ) : (
                <p className="desc-14 block">{C.noPages}</p>
              ))}
          </div>
        </>
      )}
    </section>
  )
}
