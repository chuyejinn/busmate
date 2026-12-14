// 서비스 워커에 붙는 푸시 처리(SPEC 5.5): 하차·환승 알림, 저녁 알림. 앱이 꺼져 있어도 시스템 알림으로 뜬다.
self.addEventListener('push', (event) => {
  let data = {}
  try {
    data = event.data ? event.data.json() : {}
  } catch {
    data = { title: 'BUSMATE', body: event.data ? event.data.text() : '' }
  }
  event.waitUntil(self.registration.showNotification(data.title || 'BUSMATE', { body: data.body || '', tag: data.tag, renotify: Boolean(data.tag) }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => (list.length ? list[0].focus() : self.clients.openWindow('/'))),
  )
})
