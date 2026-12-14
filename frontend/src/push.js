// Web Push 구독(SPEC 2.4): 처음 출발할 때 한 번 알림 허용을 묻고 구독을 서버에 저장한다.
// 서버에 키가 없거나 기기가 지원하지 않으면 조용히 넘어간다(앱 안 소리·음성 알림으로 대신, DEC-091).
import { getJson, sendJson } from './api'

const ASKED_KEY = 'pushAsked'

export const pushSupported = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

function keyBytes(base64url) {
  const text = atob(base64url.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(base64url.length / 4) * 4, '='))
  return Uint8Array.from(text, (ch) => ch.charCodeAt(0))
}

// 결과: 'on' | 'off'(지원 안 함·서버 키 없음) | 'denied'
export async function enablePush({ ask = true } = {}) {
  try {
    if (!pushSupported()) return 'off'
    const { public_key: key } = await getJson('/push/key')
    if (!key) return 'off'
    if (Notification.permission === 'denied') return 'denied'
    if (Notification.permission !== 'granted') {
      if (!ask) return 'off'
      if ((await Notification.requestPermission()) !== 'granted') return 'denied'
    }
    const reg = await navigator.serviceWorker.ready
    const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(key) }))
    const { endpoint, keys } = sub.toJSON()
    await sendJson('/push/subscribe', { endpoint, keys })
    return 'on'
  } catch {
    return 'off'
  }
}

// 처음 출발할 때 한 번만 묻는다. 버튼을 누른 그 순간에 불러야 아이폰이 허용 창을 띄운다
export function askPushOnce(storage) {
  if (storage.getItem(ASKED_KEY)) return enablePush({ ask: false })
  storage.setItem(ASKED_KEY, '1')
  return enablePush()
}
