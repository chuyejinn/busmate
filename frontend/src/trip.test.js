import { describe, expect, it } from 'vitest'
import {
  moreToRide,
  barOf,
  boardButton,
  dateText,
  defaultChoice,
  directionOf,
  estimateOf,
  missionLine,
  recentRow,
  routeFormOk,
  stopsOf,
  stopGroups,
  directionNote,
  scriptLines,
  scriptScroll,
  studyDaysText,
  ticketOf,
  trackingText,
  weekBars,
} from './trip'

const WORK = { id: 1, name: '출근', direction: 'work', default: true, minutes: 110, buses: ['302', '8106'], from: '계양', to: '판교' }
const LEGS = [
  { bus_no: '302', from: '계양', to: '부천터미널소풍', minutes: 30, wait_minutes: 0, start_pct: 0, end_pct: 27 },
  { bus_no: '8106', from: '부천터미널소풍', to: '판교', minutes: 75, wait_minutes: 5, start_pct: 32, end_pct: 100 },
]
const pos = (over) => ({
  started: true, tracking: 'time', leg: 0, legs: LEGS, phase: 'riding', stops_left: 8, alert: null, progress: 9,
  arrive_time: '08:40', boarded_at: '06:50', ...over,
})

describe('홈 티켓(SPEC 3.1·3.2)', () => {
  it('날짜를 "12월 9일 화요일"로 쓴다', () => {
    expect(dateText(new Date(2026, 11, 15, 6, 50))).toBe('12월 15일 화요일')
  })
  it('시각에 맞는 기본 노선을 고르고, 없으면 마지막 시간만(없으면 40분)', () => {
    expect(defaultChoice([{ ...WORK, default: false }, WORK], 0)).toEqual({ kind: 'route', route: WORK })
    expect(defaultChoice([], 60)).toEqual({ kind: 'time', minutes: 60 })
    expect(defaultChoice([], 0)).toEqual({ kind: 'time', minutes: 40 })
  })
  it('출발 = 지금, 도착 = 지금 + 구간 예상 분 합계', () => {
    const t = ticketOf({ kind: 'route', route: WORK }, new Date(2026, 11, 15, 6, 50))
    expect(t).toEqual({ departTime: '06:50', arriveTime: '08:40', minutes: 110, departStop: '계양', arriveStop: '판교', buses: ['302', '8106'] })
    expect(ticketOf({ kind: 'time', minutes: 40 }, new Date(2026, 11, 15, 23, 40)).arriveTime).toBe('00:20')
  })
  it('인사의 방향은 노선 방향, 시간만이면 모드', () => {
    expect(directionOf({ kind: 'route', route: WORK }, 'evening')).toBe('출근')
    expect(directionOf({ kind: 'time', minutes: 40 }, 'evening')).toBe('퇴근')
  })
})

describe('이번 주·최근 공부(1-2)', () => {
  const week = [
    { minutes: 40, state: 'done', rest: false },
    { minutes: 65, state: 'today', rest: false },
    { minutes: 0, state: 'empty', rest: false },
    { minutes: 0, state: 'rest', rest: true },
    { minutes: 10, state: 'done', rest: true },
  ]
  it('가장 많이 한 날을 100px로, 오늘은 코랄, 쉬는 날은 "쉼"', () => {
    const bars = weekBars(week)
    expect(bars.map((b) => b.kind)).toEqual(['done', 'today', 'empty', 'rest', 'done'])
    expect(bars.map((b) => b.height)).toEqual([62, 100, null, null, 15])
    expect(bars.map((b) => b.value)).toEqual(['40분', '65분', '', '쉼', '10분'])
    expect(bars[1].today).toBe(true)
  })
  it('오늘 아직 안 했으면 빈 막대', () => {
    expect(weekBars([{ minutes: 0, state: 'today', rest: false }])[0].kind).toBe('empty')
  })
  it('최근 공부 한 줄', () => {
    const item = { date: '2026-12-14', minutes: 40, title: 'CNN 기초', mode_name: '퇴근 정리', condition: 'normal', correct: 4, answered: 5 }
    expect(recentRow(item, '2026-12-15')).toEqual({ title: '월요일 퇴근 정리', sub: 'CNN 기초 · 정답률 80%', minutes: '40분' })
    expect(recentRow({ ...item, condition: 'tired' }, '2026-12-14')).toMatchObject({ title: '오늘 퇴근 정리', sub: 'CNN 기초 · 피곤 모드' })
    expect(recentRow({ ...item, answered: 0 }, '2026-12-15').sub).toBe('CNN 기초 · 듣기만')
  })
})

describe('듣기 화면 노선 막대·탔어요(SPEC 5.2·5.3)', () => {
  it('추적 방식 글', () => {
    expect(trackingText(null)).toBe('시간 기준')
    expect(trackingText(pos({ tracking: 'bus_api' }))).toBe('내 버스 따라가는 중 · 302번')
    expect(trackingText(pos({ phase: 'waiting' }))).toBe('환승 중 · 시간 기준으로 계산')
    expect(trackingText(pos({ why: 'not_found' }))).toBe('시간 기준 · 302번 · 내 버스를 찾는 중')
    expect(trackingText(pos({ why: 'no_ids' }))).toBe('시간 기준 · 302번 · 노선에 버스 정보가 없어요')
  })
  it('막대: 지나온 %, 환승 틈, 이름표, 도착 시각', () => {
    expect(barOf(pos())).toEqual({
      progress: 9,
      gaps: [27],
      labels: [
        { text: '302', left: 0, now: true },
        { text: '8106', left: 32, now: false },
      ],
      transfers: [{ left: 27, now: false }],
      end: '08:40 도착',
    })
    expect(barOf(pos({ phase: 'waiting' })).transfers[0].now).toBe(true)
  })
  it('"탔어요"는 처음 탈 때와 환승 때만 크게 보인다', () => {
    expect(boardButton(pos({ started: false, phase: 'ready' }))).toEqual({ leg: 0, text: '302번에 탔어요' })
    expect(boardButton(pos())).toBeNull()
    expect(boardButton(pos({ alert: 'transfer' }))).toEqual({ leg: 1, text: '8106번에 탔어요' })
    expect(boardButton(pos({ phase: 'waiting' }))).toEqual({ leg: 1, text: '8106번에 탔어요' })
    expect(boardButton(pos({ leg: 1, alert: 'alight' }))).toBeNull()
    expect(boardButton(pos({ phase: 'arrived', leg: 1 }))).toBeNull()
    const timeOnly = { started: false, phase: 'ready', leg: 0, legs: [{ bus_no: null, from: null, to: null }] }
    expect(boardButton(timeOnly)).toBeNull() // 노선 없이 시간만이면 묻지 않는다
  })
})

describe('노선 미션 줄(SPEC 8.1)', () => {
  const missions = {
    items: [
      { at: 0, text: '퀴즈 10문제 풀기', done: true },
      { at: 'transfer', text: '기다리는 동안 요약 듣기', done: false },
      { at: 1, text: '듣기 구간 끝까지 듣기', done: false },
      { at: 'arrive', text: '내리기 전 정리 카드 저장', done: false },
    ],
  }
  it('정류장 → 구간 → 내리는 곳 → 환승 기다림 → 타는 곳 → 구간 → 도착 순서', () => {
    const rows = missionLine(pos(), missions)
    expect(rows.map((r) => (r.type === 'stop' ? r.name : r.kind))).toEqual(['계양', 'bus', '부천터미널소풍', 'wait', '부천터미널소풍', 'bus', '판교'])
    expect(rows[1]).toMatchObject({ state: 'now', here: true, bus: '302', missions: [missions.items[0]] })
    expect(rows[2].note).toBe('8정거장 남음 · 하차')
    expect(rows[3].missions).toEqual([missions.items[1]])
    expect(rows[4].note).toBe('8106 탑승')
    expect(rows[6]).toMatchObject({ coral: true, note: '08:40 도착', missions: [missions.items[3]] })
    expect(rows[0]).toMatchObject({ on: true, note: '06:50 탑승' })
  })
  it('환승 뒤에는 앞 구간이 지나온 곳', () => {
    const rows = missionLine(pos({ leg: 1 }), missions)
    expect(rows[1].state).toBe('done')
    expect(rows[3].state).toBe('done')
    expect(rows[5]).toMatchObject({ state: 'now', here: true })
    expect(missionLine(pos({ phase: 'waiting' }), missions)[3]).toMatchObject({ state: 'now', here: true })
  })
})

describe('새 노선 추가(1-4)', () => {
  const buses = [
    { busNo: '302', from: '계양', to: '부천터미널소풍', minutes: '30', stops: '12', cityCode: 23, routeId: 'ICB302', fromId: 'A', fromOrd: 7, toId: 'B', toOrd: 19 },
    { busNo: '8106', from: '부천터미널소풍', to: '판교', minutes: '75', stops: '' },
  ]
  it('같은 정류장 환승은 한 줄에 transfer와 다음 버스를 함께 둔다', () => {
    expect(stopsOf(buses, 5)).toEqual([
      { name: '계양', bus_no: '302', city_code: 23, route_id: 'ICB302', stop_id: 'A', stop_ord: 7, minutes_from_prev: 0 },
      { name: '부천터미널소풍', minutes_from_prev: 30, stop_id: 'B', stops_from_prev: 12, bus_no: '8106', transfer: true, wait_minutes: 5 },
      { name: '판교', minutes_from_prev: 75 },
    ])
  })
  it('다른 정류장으로 걸어가 타면 줄을 나눈다', () => {
    const walk = [buses[0], { ...buses[1], from: '부천터미널 건너편' }]
    const stops = stopsOf(walk, 5)
    expect(stops.map((s) => s.name)).toEqual(['계양', '부천터미널소풍', '부천터미널 건너편', '판교'])
    expect(stops[1].transfer).toBe(true)
    expect(stops[2]).toMatchObject({ bus_no: '8106', minutes_from_prev: 5 })
  })
  it('정거장 수를 적지 않아도 고른 정류장 순번 차이로 채운다', () => {
    expect(stopsOf([{ ...buses[0], stops: '' }], 5)[1].stops_from_prev).toBe(12)
  })
  it('예상 이동 시간과 빈칸 검사', () => {
    expect(estimateOf(buses, 5)).toBe(110)
    expect(routeFormOk('출근', buses)).toBe(true)
    expect(routeFormOk(' ', buses)).toBe(false)
    expect(routeFormOk('출근', [{ ...buses[0], minutes: '' }])).toBe(false)
  })
})

describe('설정 › 연속 기록 줄', () => {
  it('이어진 요일은 "월~금", 띄엄띄엄이면 나열', () => {
    expect(studyDaysText([1, 2, 3, 4, 5])).toBe('월~금')
    expect(studyDaysText([1, 3, 5])).toBe('월·수·금')
    expect(studyDaysText([6, 7])).toBe('토·일')
    expect(studyDaysText([])).toBe('쉼')
  })
})

describe('새 노선 정류장 방향', () => {
  const route = { start: '차고지', end: '공항' }
  const list = [
    { stop_id: 'A', name: '체육관', ord: 1, turn: 0 },
    { stop_id: 'B', name: '공항', ord: 2, turn: 0 },
    { stop_id: 'C', name: '체육관', ord: 3, turn: 1 },
  ]
  it('가는 길과 돌아오는 길을 방향 이름으로 묶는다', () => {
    const groups = stopGroups(list, route, 'from')
    expect(groups.map((g) => [g.label, g.stops.map((s) => s.stop_id)])).toEqual([
      ['공항 방향', ['A', 'B']],
      ['차고지 방향', ['C']],
    ])
  })
  it('내릴 곳은 탈 곳 뒤 정류장만, 방향 정보가 없으면 제목 없이 한 묶음', () => {
    expect(stopGroups(list, route, 'to', 1).flatMap((g) => g.stops.map((s) => s.stop_id))).toEqual(['B', 'C'])
    expect(stopGroups([{ stop_id: 'A', ord: 1 }, { stop_id: 'B', ord: 2 }], route, 'from')).toEqual([{ turn: undefined, label: null, stops: [{ stop_id: 'A', ord: 1 }, { stop_id: 'B', ord: 2 }] }])
  })
  it('방향이 같으면 방향 안내, 다르면 경고', () => {
    expect(directionNote({ fromTurn: 0, toTurn: 0 }, route)).toEqual({ warn: false, text: '공항 방향 버스를 타요' })
    expect(directionNote({ fromTurn: 1 }, route).text).toBe('차고지 방향 버스를 타요')
    expect(directionNote({ fromTurn: 0, toTurn: 1 }, route).warn).toBe(true)
    expect(directionNote({}, route)).toBe(null)
  })
})

describe('눈 모드 듣기 글', () => {
  it('문장을 두 개씩 묶어 문단으로 나눈다', () => {
    expect(scriptLines('하나예요. 둘이에요! 셋일까요? 넷이에요.')).toEqual(['하나예요. 둘이에요!', '셋일까요? 넷이에요.'])
    expect(scriptLines('줄 하나\n줄 둘\n줄 셋')).toEqual(['줄 하나 줄 둘', '줄 셋'])
    expect(scriptLines(null)).toEqual([])
  })
  it('재생 비율만큼 내려가고 짧은 글은 그대로 둔다', () => {
    expect(scriptScroll(0.5, 1000, 200)).toBe(400)
    expect(scriptScroll(2, 1000, 200)).toBe(800)
    expect(scriptScroll(0.5, 100, 200)).toBe(0)
  })
})

describe('moreToRide (DEC-100)', () => {
  const legs = [{ bus_no: '302' }, { bus_no: '8106' }]
  it('갈아탈 버스가 남았으면 이동을 끝내지 않는다', () => {
    expect(moreToRide({ started: true, phase: 'riding', leg: 0, legs })).toBe(true)
    expect(moreToRide({ started: true, phase: 'waiting', leg: 0, legs })).toBe(true)
  })
  it('마지막 버스이거나 끝났거나 노선이 없으면 끝낸다', () => {
    expect(moreToRide({ started: true, phase: 'riding', leg: 1, legs })).toBe(false)
    expect(moreToRide({ started: true, phase: 'done', leg: 0, legs })).toBe(false)
    expect(moreToRide({ started: true, phase: 'riding', leg: 0, legs: [{ bus_no: null }] })).toBe(false)
    expect(moreToRide(null)).toBe(false)
  })
})
