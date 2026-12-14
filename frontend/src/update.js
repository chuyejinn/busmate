// 새 버전 자동 반영(DEC-068): 진행 중인 활동이 없는 화면에서만 새로고침한다.

// 홈('/')과 로그인 화면만 안전하다. 듣기·퀴즈·계획 만드는 중 등 나머지는 떠날 때까지 기다린다.
export const isSafeScreen = (path, loggedIn) => !loggedIn || path === '/'

// 새 서비스 워커가 제어권을 가졌고(pending) 지금 화면이 안전하면 새로고침해도 된다.
export const shouldReload = ({ pending, path, loggedIn }) => pending && isSafeScreen(path, loggedIn)

// 버전 표시(DEC-077): 빌드 시각을 한국 시각 "12/10 11:29"로
export function formatBuild(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const k = new Date(d.getTime() + 9 * 3600 * 1000) // KST(UTC+9, 서머타임 없음)
  const p = (n) => String(n).padStart(2, '0')
  return `${p(k.getUTCMonth() + 1)}/${p(k.getUTCDate())} ${p(k.getUTCHours())}:${p(k.getUTCMinutes())}`
}

// 자동 반영으로 새로고침하기 직전에 표시하고, 다시 열렸을 때 한 번만 꺼낸다
const UPDATED_KEY = 'busmate-updated'
export const markUpdated = (storage) => storage.setItem(UPDATED_KEY, '1')
export function takeUpdated(storage) {
  const was = storage.getItem(UPDATED_KEY) === '1'
  storage.removeItem(UPDATED_KEY)
  return was
}
