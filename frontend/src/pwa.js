// 서비스 워커 등록과 새 버전 반영(DEC-068). 판단은 update.js 순수 함수에 둔다.
import { registerSW } from 'virtual:pwa-register'
import { markUpdated, shouldReload } from './update'

const state = { pending: false, path: '/', loggedIn: false }

function reloadIfSafe() {
  if (!shouldReload(state)) return
  markUpdated(sessionStorage) // 다시 열리면 "새 버전으로 바꿨어요"(DEC-077)
  window.location.reload()
}

// App이 화면(경로·로그인)이 바뀔 때마다 알려 준다. 새 버전이 기다리고 있으면 안전한 화면에서 적용한다.
export function setScreen(path, loggedIn) {
  state.path = path
  state.loggedIn = loggedIn
  reloadIfSafe()
}

export function startUpdates() {
  registerSW({
    immediate: true,
    // 새 서비스 워커가 활성화돼 제어권을 가졌다(autoUpdate). 바로 새로고침하지 않고 화면을 본다.
    onNeedReload() {
      state.pending = true
      reloadIfSafe()
    },
    // 처음 열 때와 앱이 다시 보일 때 새 버전을 확인한다(아이폰 앱은 프로세스가 남아 있다).
    onRegisteredSW(_url, registration) {
      if (!registration) return
      const check = () => registration.update().catch(() => {}) // 오프라인이면 다음에 다시 확인
      check()
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') check()
      })
    },
  })
}
