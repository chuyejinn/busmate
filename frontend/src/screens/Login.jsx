import { useState } from 'react'
import { APP_NAME, VOICE_COPY } from '../constants'
import { login } from '../api'

const C = VOICE_COPY.login

export default function Login({ onLogin }) {
  const [password, setPassword] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    const r = await login(password)
    setBusy(false)
    if (r === 'ok') onLogin()
    else setResult(r)
  }

  return (
    <section className="screen charcoal">
      <form className="pad" onSubmit={submit}>
        <header className="app-head">
          <span className="logo">{APP_NAME}</span>
        </header>
        <h1 className="h-28 mt-36">{C.title}</h1>
        <p className="sub-15">{C.sub}</p>
        <input
          className="input mt-32"
          type="password"
          autoComplete="current-password"
          aria-label={C.placeholder}
          placeholder={C.placeholder}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoFocus
        />
        {result && (
          <p className="form-msg" role="alert">
            {C[result]}
          </p>
        )}
        <div className="bottom-stack">
          <button className="btn-primary wide" type="submit" disabled={!password || busy}>
            {C.submit}
          </button>
        </div>
      </form>
    </section>
  )
}
