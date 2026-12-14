// 계획 미리 만들기(SPEC 4.1, DEC-020). 화면 없이 vitest로 테스트한다.
import { VOICE_COPY } from './constants'

export const PREFETCH_POLL_MS = 3000 // 만드는 중일 때 다시 묻는 간격(DEC-083)

// 홈에 들어올 때 1번. 이동 분은 서버가 가장 최근 계획에서 정하고, 컨디션은 기본(보통)이다.
// 출발 때 POST /plans가 같은 조건의 미리 만든 계획을 찾아 쓴다.
// 노선을 골랐으면 route_id도 보낸다: 서버가 그 노선의 예상 분으로 만든다(task13)
export function prefetchPlan(api, condition, routeId = null) {
  const body = routeId ? { condition, route_id: routeId } : { condition }
  return api('/plans/prefetch', { method: 'POST', body: JSON.stringify(body) }).catch(() => null)
}

const readJson = (res) => (res?.ok ? res.json() : null)

// 미리 만들기를 시작하고 상태({plan_id, ready, building} 또는 null)를 onStatus로 알린다.
// 만드는 중이면 GET /plans/prefetch로 끝날 때까지 다시 묻는다(새로 만들지 않음, DEC-083). 돌려준 함수로 멈춘다.
export function watchPrefetch(api, condition, onStatus, pollMs = PREFETCH_POLL_MS, routeId = null) {
  let stopped = false
  let timer = null
  const poll = async () => {
    const status = await api(`/plans/prefetch?condition=${condition}${routeId ? `&route_id=${routeId}` : ''}`)
      .then(readJson)
      .catch(() => null)
    if (stopped) return
    onStatus(status)
    if (status?.building) timer = setTimeout(poll, pollMs)
  }
  Promise.resolve(prefetchPlan(api, condition, routeId))
    .then(readJson)
    .catch(() => null)
    .then((status) => {
      if (stopped) return
      if (status?.ready) onStatus(status)
      else poll()
    })
  return () => {
    stopped = true
    clearTimeout(timer)
  }
}

// 홈에 보일 한 줄. 미리 만든 것은 기본 컨디션 계획이라 컨디션을 바꾸면(출발 때 새로 만듦) 보이지 않는다.
export function prefetchNote(status, condition, defaultCondition) {
  if (condition !== defaultCondition) return null
  if (status?.ready) return VOICE_COPY.home.prefetchReady
  if (status?.building) return VOICE_COPY.home.prefetchBuilding
  return null
}

// 진행 단계 없이 바로 온 {plan_id}는 미리 만든 계획이다 → 계획 확인 화면으로 바로 간다
export const reusedPlanPath = (event, stepCount) => (event.plan_id && stepCount === 0 ? `/plan/${event.plan_id}` : null)
