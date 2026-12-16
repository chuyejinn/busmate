// 노선·이동·기록 화면(1, 1-2, 1-3, 3, 7, 9-1)의 순수 로직. 화면 없이 vitest로 테스트한다(DEC-052).
import { VOICE_COPY } from './constants'

const pad = (n) => String(n).padStart(2, '0')

export const clockTime = (date) => `${pad(date.getHours())}:${pad(date.getMinutes())}`

export const addMinutes = (date, minutes) => new Date(date.getTime() + minutes * 60000)

// 홈 맨 위 날짜: "12월 9일 화요일"
export function dateText(date) {
  const C = VOICE_COPY.home
  return C.date(date.getMonth() + 1, date.getDate(), C.weekdays[date.getDay()])
}

// 홈에서 고른 이동: {kind: 'route', route} | {kind: 'time', minutes}. 고르지 않았으면 시각에 맞는 기본 노선,
// 노선이 없으면 가장 최근에 쓴 "시간만" 분(없으면 40분)
export function defaultChoice(routes, lastMinutes) {
  const route = routes.find((r) => r.default) ?? null
  return route ? { kind: 'route', route } : { kind: 'time', minutes: lastMinutes || 40 }
}

export const choiceMinutes = (choice) => (choice.kind === 'route' ? choice.route.minutes : choice.minutes)

// 티켓 카드: 출발 = 지금, 도착 = 지금 + 구간 예상 분 합계(SPEC 3.1)
export function ticketOf(choice, now) {
  const C = VOICE_COPY.home
  const minutes = choiceMinutes(choice)
  const base = { departTime: clockTime(now), arriveTime: clockTime(addMinutes(now, minutes)), minutes }
  if (choice.kind === 'route') {
    const r = choice.route
    return { ...base, departStop: r.from, arriveStop: r.to, buses: r.buses }
  }
  return { ...base, departStop: C.now, arriveStop: '', buses: [C.timeOnly] }
}

// 인사 한 줄의 방향: 고른 노선 방향, 시간만이면 모드(오후 3시 전 출근)
export function directionOf(choice, mode) {
  const C = VOICE_COPY.home.directions
  if (choice.kind === 'route' && choice.route.direction !== 'other') return C[choice.route.direction]
  return mode === 'morning' ? C.work : C.home
}

// 이번 주 막대(1-2): 높이는 가장 많이 한 날을 100px로. 쉬는 날은 점선 "쉼"
export function weekBars(week) {
  const C = VOICE_COPY.home
  const max = Math.max(1, ...week.map((d) => d.minutes))
  return week.map((d, i) => {
    const has = d.minutes > 0
    const kind = d.state === 'today' ? (has ? 'today' : 'empty') : has ? 'done' : d.rest ? 'rest' : 'empty'
    return {
      label: C.weekLabels[i],
      kind,
      today: d.state === 'today',
      height: has ? Math.max(8, Math.round((d.minutes / max) * 100)) : null,
      value: has ? VOICE_COPY.common.minutes(d.minutes) : kind === 'rest' ? C.rest : '',
    }
  })
}

// 최근 공부 한 줄: "월요일 퇴근 정리", "CNN 기초 · 정답률 80%"
export function recentRow(item, today) {
  const C = VOICE_COPY.home
  const [y, m, d] = item.date.split('-').map(Number)
  const date = new Date(y, m - 1, d)
  const label = item.date === today ? VOICE_COPY.wrong.today : `${C.weekdays[date.getDay()]}요일`
  const tail =
    item.condition === 'tired' ? C.tiredMode : item.answered ? C.accuracy(Math.round((100 * item.correct) / item.answered)) : C.noQuiz
  return { title: C.recentDay(label, item.mode_name || ''), sub: C.recentSub(item.title, tail), minutes: VOICE_COPY.common.minutes(item.minutes) }
}

// 듣기 화면 맨 위 추적 방식 글
export function trackingText(pos) {
  const C = VOICE_COPY.listen
  if (!pos) return C.tracking.time
  if (pos.phase === 'waiting') return C.trackingWait
  const text = C.trackingBus(C.tracking[pos.tracking], pos.legs[pos.leg]?.bus_no)
  // 시간 기준인 까닭을 덧붙인다(DEC-098). 버스 번호가 없는 '시간만' 계획은 그대로
  const why = pos.tracking === 'time' && pos.started && pos.legs[pos.leg]?.bus_no && C.trackingWhy[pos.why]
  return why ? `${text} · ${why}` : text
}

// 노선 진행 막대(3): 지나온 % · 환승 틈 · 이름표 자리
export function barOf(pos) {
  const legs = pos.legs
  return {
    progress: pos.progress,
    gaps: legs.slice(0, -1).map((leg) => leg.end_pct),
    labels: legs.map((leg, i) => ({ text: leg.bus_no ?? VOICE_COPY.missions.timeOnly, left: leg.start_pct, now: i === pos.leg && pos.phase !== 'waiting' })),
    transfers: legs.slice(0, -1).map((leg, i) => ({ left: leg.end_pct, now: pos.phase === 'waiting' && pos.leg === i })),
    end: VOICE_COPY.missions.arriveAt(pos.arrive_time), // 정류장 이름은 길어 이름표끼리 겹친다. 이름은 아래 '내릴 곳'에 보인다
  }
}

// 지금 보여 줄 큰 "탔어요" 버튼: 아직 안 탔으면 첫 버스, 환승 직전·대기 중이면 다음 버스. 없으면 null(SPEC 5.2)
export function boardButton(pos) {
  const C = VOICE_COPY.listen
  if (!pos || pos.phase === 'done' || pos.phase === 'arrived') return null
  const text = (leg) => (leg.bus_no ? C.boardBus(leg.bus_no) : C.board)
  if (!pos.started) return pos.legs[0].bus_no ? { leg: 0, text: text(pos.legs[0]) } : null
  const next = pos.legs[pos.leg + 1]
  if (next && (pos.phase === 'waiting' || pos.alert === 'transfer')) return { leg: pos.leg + 1, text: text(next) }
  return null
}

// 준비한 공부는 끝났지만 갈아탈 버스가 남았다(DEC-100). 이때는 이동을 끝내지 않고 "탔어요"를 기다린다
export const moreToRide = (pos) =>
  Boolean(pos && pos.started && pos.legs[0].bus_no && pos.phase !== 'done' && pos.leg < pos.legs.length - 1)

// 미션 탭(7): 정류장·구간·미션을 위에서 아래로. 지나온 구간 done, 지금 구간 now
export function missionLine(pos, missions) {
  const C = VOICE_COPY.missions
  const items = missions?.items ?? []
  const of = (at) => items.filter((m) => m.at === at)
  const rows = []
  const legs = pos.legs
  const started = pos.started
  const over = pos.phase === 'arrived' || pos.phase === 'done'
  legs.forEach((leg, i) => {
    const past = started && (i < pos.leg || (i === pos.leg && (pos.phase === 'waiting' || over)))
    const now = started && i === pos.leg && pos.phase === 'riding'
    rows.push({
      type: 'stop',
      name: leg.from ?? C.start,
      on: started && i <= pos.leg,
      note: i === 0 ? (pos.boarded_at ? C.boarded(pos.boarded_at) : '') : leg.bus_no ? C.boardNote(leg.bus_no) : '',
    })
    rows.push({ type: 'leg', kind: 'bus', state: past ? 'done' : now ? 'now' : '', bus: leg.bus_no, text: C.legAbout(leg.minutes), here: now, missions: of(i) })
    const next = legs[i + 1]
    if (!next) return
    // 내리는 정류장 → 환승 기다림(점선) → 다시 타는 정류장(시안 7)
    const waiting = started && pos.leg === i && pos.phase === 'waiting'
    rows.push({ type: 'stop', name: leg.to, on: past, note: now && pos.stops_left != null ? C.left(pos.stops_left) : '' })
    rows.push({ type: 'leg', kind: 'wait', state: started && i < pos.leg ? 'done' : waiting ? 'now' : '', chip: C.transfer, text: C.waitAbout(next.wait_minutes), here: waiting, missions: of('transfer') })
  })
  const last = legs[legs.length - 1]
  rows.push({ type: 'stop', name: last.to ?? C.arrive, coral: true, on: over, note: C.arriveAt(pos.arrive_time), missions: of('arrive') })
  return rows
}

// 새 노선 추가(1-4): 화면의 버스 줄 → POST /routes의 stops(SPEC 9, DEC-089)
export function stopsOf(buses, wait) {
  const stops = []
  buses.forEach((b, i) => {
    // 타는 정류장에 버스 번호와 공공 API용 ID를 둔다. stop_ord는 그 버스 노선에서 타는 정류장의 순번
    const board = { name: b.from.trim(), bus_no: b.busNo.trim(), city_code: b.cityCode, route_id: b.routeId, stop_id: b.fromId, stop_ord: b.fromOrd }
    const prev = stops[stops.length - 1]
    if (i === 0) stops.push({ ...board, minutes_from_prev: 0 })
    else if (prev.name === board.name) Object.assign(prev, { ...board, transfer: true, wait_minutes: wait, stop_id: board.stop_id ?? prev.stop_id })
    else {
      prev.transfer = true
      stops.push({ ...board, minutes_from_prev: wait })
    }
    const count = Number(b.stops) > 0 ? Number(b.stops) : b.toOrd > b.fromOrd ? b.toOrd - b.fromOrd : null
    stops.push({ name: b.to.trim(), minutes_from_prev: Number(b.minutes) || 0, stop_id: b.toId, stops_from_prev: count })
  })
  // 값이 없는 칸은 보내지 않는다
  return stops.map((s) => Object.fromEntries(Object.entries(s).filter(([, v]) => v !== undefined && v !== null && v !== '')))
}

// 새 노선의 정류장 고르기: 같은 이름이 가는 길·오는 길에 한 번씩 나와서 방향별로 묶어 보여 준다.
// turn 0은 기점→종점(종점 방향), 1은 돌아오는 길(기점 방향). 내릴 곳은 탈 곳 뒤 정류장만.
export function stopGroups(list, route, pick, fromOrd) {
  const C = VOICE_COPY.routes
  const groups = []
  for (const s of list) {
    if (pick === 'to' && s.ord <= (fromOrd ?? 0)) continue
    const label = s.turn == null ? null : C.toward(s.turn === 0 ? route?.end : route?.start)
    const last = groups[groups.length - 1]
    if (last && last.turn === s.turn) last.stops.push(s)
    else groups.push({ turn: s.turn, label, stops: [s] })
  }
  return groups
}

// 고른 탈 곳·내릴 곳 아래 한 줄: 어느 방향인지, 종점을 지나 돌아오는 길로 넘어갔는지
export function directionNote(b, route) {
  const C = VOICE_COPY.routes
  if (b.fromTurn == null) return null
  if (b.toTurn != null && b.toTurn !== b.fromTurn) return { warn: true, text: C.crossTurn }
  return { warn: false, text: C.towardGo(b.fromTurn === 0 ? route?.end : route?.start) }
}

export const estimateOf = (buses, wait) => buses.reduce((sum, b) => sum + (Number(b.minutes) || 0), 0) + wait * Math.max(0, buses.length - 1)

export const routeFormOk = (name, buses) => Boolean(name.trim()) && buses.every((b) => b.from.trim() && b.to.trim() && Number(b.minutes) > 0)

// 설정 › 연속 기록 줄: "월~금 · 보호권 2"
export function studyDaysText(days) {
  const names = VOICE_COPY.settings.dayNames
  const sorted = [...days].sort((a, b) => a - b)
  if (!sorted.length) return VOICE_COPY.home.rest
  const run = sorted.every((d, i) => i === 0 || d === sorted[i - 1] + 1)
  return run && sorted.length > 2 ? `${names[sorted[0] - 1]}~${names[sorted[sorted.length - 1] - 1]}` : sorted.map((d) => names[d - 1]).join('·')
}

// 눈 모드 듣기 화면: 듣는 글을 문장 두세 개씩 끊어 문단으로 보여 준다(읽기 쉽게)
export function scriptLines(script, perBlock = 2) {
  const sentences = (script ?? '').split(/(?<=[.!?。])\s+|\n+/).map((t) => t.trim()).filter(Boolean)
  const blocks = []
  for (let i = 0; i < sentences.length; i += perBlock) blocks.push(sentences.slice(i, i + perBlock).join(' '))
  return blocks
}

// 재생 비율(0~1)에 맞춘 글 상자의 스크롤 위치. 글이 상자보다 짧으면 0
export const scriptScroll = (ratio, scrollHeight, clientHeight) => Math.max(0, Math.round(Math.min(1, Math.max(0, ratio)) * (scrollHeight - clientHeight)))
