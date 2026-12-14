import { useEffect, useState } from 'react'
import { VOICE_COPY } from '../constants'
import { api } from '../api'
import { accuracyText, loadSummary, sourceText } from '../summary'

const C = VOICE_COPY.summary

export default function Summary({ go, path }) {
  const [card, setCard] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    loadSummary(api, path)
      .then(setCard)
      .catch(() => setFailed(true))
  }, [path])

  const tomorrow = card?.tomorrow.concepts ?? []
  return (
    <section className="screen charcoal">
      <div className="scroll over-cta">
        <div className="pad">
          {!card && <p className="sub-15 mt-36">{failed ? C.loadError : C.loading}</p>}
          {card && (
            <>
              <p className="eyebrow mt-36">{card.arrive_stop ? C.arrived(card.arrive_stop, card.arrive_time) : card.arrive_time}</p>
              <h1 className="h-hero s32">
                {C.studiedLead} <span className="coral">{VOICE_COPY.common.duration(card.studied_minutes)}</span>
                <br />
                {C.studiedTail}
              </h1>
              <div className="stat3">
                <div className="card">
                  <span className="desc">{C.accuracy}</span>
                  <b>{accuracyText(card)}</b>
                </div>
                <div className="card">
                  <span className="desc">{C.missions}</span>
                  <b>{card.missions ? C.missionsValue(card.missions.done, card.missions.total) : C.empty}</b>
                </div>
                <div className="card">
                  <span className="desc">{C.streak}</span>
                  <b>{card.streak != null ? VOICE_COPY.common.streak(card.streak) : C.empty}</b>
                </div>
              </div>
              <h3 className="h-18 mt-32">{C.learnedTitle}</h3>
              {card.learned.length === 0 && <p className="desc-14">{C.learnedNone}</p>}
              {card.learned.length > 0 && (
                <ol className="learned">
                    {card.learned.map((l, i) => (
                      <li key={i}>
                        <span className="n">{i + 1}</span>
                        <div>
                          <b>{l.text}</b>
                          <span>{sourceText(l.source_pages)}</span>
                        </div>
                      </li>
                    ))}
                </ol>
              )}
              <div className="tomorrow">
                <span className="tomorrow-t">{C.tomorrowTitle}</span>
                <b>{tomorrow.length ? tomorrow.join(' · ') : C.tomorrowNone}</b>
                <span className="desc-14">{tomorrow.length ? C.tomorrowDesc : C.tomorrowNoneDesc}</span>
              </div>
            </>
          )}
        </div>
      </div>
      <button className="btn-primary sum-cta" onClick={() => go('/')}>
        {C.home}
      </button>
    </section>
  )
}
