import { useEffect, useState } from 'react'
import Home from './screens/Home'
import PlanMaking from './screens/PlanMaking'
import PlanReview from './screens/PlanReview'
import Listen from './screens/Listen'
import Quiz from './screens/Quiz'
import Summary from './screens/Summary'
import Missions from './screens/Missions'
import WrongNotes from './screens/WrongNotes'
import Settings from './screens/Settings'
import Materials from './screens/Materials'
import Login from './screens/Login'
import RouteNew from './screens/RouteNew'
import Routes from './screens/Routes'
import Review from './screens/Review'
import Streak from './screens/Streak'
import Advanced from './screens/Advanced'
import { UNAUTHORIZED_EVENT, getJson, getToken, logout } from './api'
import { setScreen } from './pwa'
import { VOICE_COPY } from './constants'
import { formatBuild, takeUpdated } from './update'

// 해시 라우팅: 경로는 DESIGN 5장 "경로(제안)"을 따른다.
const ROUTES = [
  [/^\/$/, Home],
  [/^\/plan\/making$/, PlanMaking],
  [/^\/plan\/[^/]+$/, PlanReview],
  [/^\/trip\/[^/]+$/, Listen],
  [/^\/trip\/[^/]+\/quiz(\/left)?$/, Quiz], // /left: 건너뛴 문제만 다시(DEC-101)
  [/^\/summary\/[^/]+$/, Summary],
  [/^\/missions$/, Missions],
  [/^\/wrong$/, WrongNotes],
  [/^\/settings$/, Settings],
  [/^\/settings\/materials$/, Materials],
  [/^\/settings\/routes$/, Routes],
  [/^\/settings\/streak$/, Streak],
  [/^\/settings\/advanced$/, Advanced],
  [/^\/routes\/new$/, RouteNew],
  [/^\/wrong\/review$/, Review],
  [/^\/wrong\/retry\/\d+$/, Review],
]

// 경로 맞추기는 ?뒤(정리 카드의 at·sec)를 떼고 한다
const currentPath = () => window.location.hash.slice(1) || '/'
const QUIZ_MODE_KEY = 'quizMode'

export default function App() {
  const [path, setPath] = useState(currentPath)
  const [quizMode, setQuizModeState] = useState(() => (localStorage.getItem(QUIZ_MODE_KEY) === 'eye' ? 'eye' : 'ear'))
  // 이동 중에 바꾼 방식도 기억한다. 기본값은 설정(서버)에서 온다(SPEC 8.3)
  const setQuizMode = (m) => {
    localStorage.setItem(QUIZ_MODE_KEY, m)
    setQuizModeState(m)
  }
  const [planRequest, setPlanRequest] = useState(null) // 홈에서 고른 {minutes, condition}
  const [loggedIn, setLoggedIn] = useState(() => Boolean(getToken()))
  const [updated, setUpdated] = useState(() => takeUpdated(sessionStorage)) // 방금 새 버전으로 새로고침됨

  useEffect(() => {
    if (!updated) return undefined
    const timer = setTimeout(() => setUpdated(false), 3000)
    return () => clearTimeout(timer)
  }, [updated])

  useEffect(() => {
    const onHash = () => setPath(currentPath())
    const onUnauthorized = () => setLoggedIn(false)
    window.addEventListener('hashchange', onHash)
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
    return () => {
      window.removeEventListener('hashchange', onHash)
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
    }
  }, [])

  // 로그인하면 서버 설정을 한 번 읽어 퀴즈 기본 방식·알림 방식을 맞춘다(SPEC 9 /settings)
  useEffect(() => {
    if (!loggedIn) return
    getJson('/settings')
      .then((cfg) => {
        localStorage.setItem('alertMethod', cfg.alert_method)
        localStorage.setItem(QUIZ_MODE_KEY, cfg.quiz_mode_default)
        setQuizModeState(cfg.quiz_mode_default)
      })
      .catch(() => {})
  }, [loggedIn])

  // 새 버전이 기다리고 있으면 홈·로그인 화면에 왔을 때 적용한다(DEC-068).
  useEffect(() => setScreen(path, loggedIn), [path, loggedIn])

  const go = (p) => {
    window.location.hash = p
  }
  const onLogout = async () => {
    await logout()
    go('/')
    setLoggedIn(false)
  }
  const toast = updated && <p className="toast">{VOICE_COPY.update.done(formatBuild(import.meta.env.VITE_BUILD_TIME))}</p>
  if (!loggedIn)
    return (
      <>
        {toast}
        <Login onLogin={() => setLoggedIn(true)} />
      </>
    )
  const Screen = ROUTES.find(([re]) => re.test(path))?.[1] ?? Home
  return (
    <>
      {toast}
      <Screen
      key={path}
      path={path}
      go={go}
      quizMode={quizMode}
      setQuizMode={setQuizMode}
      planRequest={planRequest}
      setPlanRequest={setPlanRequest}
      onLogout={onLogout}
      />
    </>
  )
}
