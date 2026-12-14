// 백엔드 호출. 토큰은 localStorage에 두고 모든 요청에 Bearer로 보낸다(SPEC 2.1).
// 배포에서는 백엔드(Railway) 주소를 VITE_API_BASE로 받는다. 로컬은 Vite 프록시 /api → :8000.
const BASE = import.meta.env.VITE_API_BASE || '/api'
const TOKEN_KEY = 'token'
export const UNAUTHORIZED_EVENT = 'unauthorized'

export const getToken = () => localStorage.getItem(TOKEN_KEY)

export async function api(path, options = {}) {
  // 파일 업로드(FormData)는 브라우저가 Content-Type(경계 포함)을 직접 붙인다.
  const json = options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }
  const res = await fetch(BASE + path, {
    ...options,
    headers: { ...json, Authorization: `Bearer ${getToken()}`, ...options.headers },
  })
  if (res.status === 401) {
    // 토큰이 없거나 틀리면 지우고 로그인 화면으로 보낸다.
    localStorage.removeItem(TOKEN_KEY)
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
  }
  return res
}

// 결과: 'ok' | 'wrong' | 'error'
export async function login(password) {
  try {
    const res = await fetch(BASE + '/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
    })
    if (res.status === 401) return 'wrong'
    if (!res.ok) return 'error'
    localStorage.setItem(TOKEN_KEY, (await res.json()).token)
    return 'ok'
  } catch {
    return 'error'
  }
}

// 서버 세션을 지우고, 서버에 닿지 않아도 앱의 토큰은 지운다.
export async function logout() {
  await api('/auth/logout', { method: 'POST' }).catch(() => {})
  localStorage.removeItem(TOKEN_KEY)
}

// POST /plans는 SSE라 fetch 스트림으로 받는다(EventSource는 POST 불가, SPEC 4.1).
// signal로 요청을 끊으면 서버가 생성을 멈추고 계획을 지운다.
export async function streamPlan(body, onEvent, signal) {
  const res = await api('/plans', { method: 'POST', body: JSON.stringify(body), signal })
  if (!res.ok) throw new Error(`plans ${res.status}`)
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) return
    buf += value
    const parts = buf.split('\n\n')
    buf = parts.pop()
    for (const part of parts) {
      if (part.startsWith('data: ')) onEvent(JSON.parse(part.slice(6)))
    }
  }
}

// JSON 받기·보내기. 실패(4xx·5xx)는 예외로 올린다
export const getJson = (path) => api(path).then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))

export function sendJson(path, body, method = 'POST') {
  return api(path, { method, body: JSON.stringify(body ?? {}) }).then((res) =>
    res.ok ? (res.status === 204 ? null : res.json()) : Promise.reject(new Error(String(res.status))),
  )
}
