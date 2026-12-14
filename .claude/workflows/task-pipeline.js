export const meta = {
  name: 'task-pipeline',
  description: 'task 하나를 generator → (static_reviewer · unit_tester · e2e_tester 동시) → compound → verifier 순으로, verifier passing까지 최대 3회 반복(3회에도 안 되면 중단, REPORT.md에 사유), 마지막에 cleaner. 컨텍스트 80% 이상이면 loop를 멈추고 progress_tracker로 인계',
  whenToUse: 'doc/tasks/taskN.md 하나를 구현·검증·완료 판정할 때. args: {task: "doc/tasks/task1.md", now: "YYYY-MM-DD HH:MM", device_results?: "아이폰 확인 결과", loops_done?: 이전 세션에서 끝낸 loop 수, resume?: true(컨텍스트로 멈춘 task를 이어서 할 때), human_results?: "사람 확인 결과", verify_only?: true(사용자 확인 결과만 넣고 verifier부터 다시), feedback?: "사용자가 고치라고 한 것(loops_done과 함께, 다음 loop의 generator에게 전달)"}',
  phases: [
    { title: 'Generate', detail: 'generator가 task 구현 또는 Findings 반영' },
    { title: 'Static review', detail: 'static_reviewer' },
    { title: 'Unit test', detail: 'unit_tester' },
    { title: 'E2E test', detail: 'e2e_tester (Playwright MCP)' },
    { title: 'Compound', detail: 'COMPOUND.md에 ERROR·WHY·FIX 기록' },
    { title: 'Verify', detail: 'verifier가 REPORT.md·task state 갱신, 완료 판정' },
    { title: 'Handoff', detail: '컨텍스트 80% 이상: progress_tracker가 PROGRESS.md에 인계 기록' },
    { title: 'Clean', detail: 'cleaner: 세션 종료 체크리스트, QUALITY.md, 임시 파일 정리' },
  ],
}

const MAX_LOOPS = 3
const task = args && args.task
if (!task) throw new Error('args.task가 필요합니다. 예: {task: "doc/tasks/task1.md", now: "2026-12-09 16:00"}')
const now = (args && args.now) || '시각 미기재'
const deviceResults = (args && args.device_results) || '없음'
const humanResults = (args && args.human_results) || '없음'
const verifyOnly = !!(args && args.verify_only)
const userFeedback = (args && args.feedback) || ''
const loopsDone = (args && args.loops_done) || 0 // 이전 세션에서 이미 쓴 loop 수. 3 loop 제한은 세션을 넘어 합산한다
const resuming = !!(args && args.resume) || loopsDone > 0
if (loopsDone >= MAX_LOOPS && !verifyOnly) throw new Error(`${task}는 이미 ${loopsDone}/${MAX_LOOPS} loop를 썼습니다. REPORT.md를 보고 사용자에게 보고하세요`)

// loop 안의 에이전트가 스스로 판단해 보고한다(workflow는 컨텍스트 사용량을 직접 볼 수 없다).
const CONTEXT_RULE = '\n\n[컨텍스트 규칙] 작업 중 네 컨텍스트 윈도우가 80% 이상 찼다고 판단되면(시스템의 컨텍스트 경고, 또는 읽고 쓴 양이 매우 많을 때) 안전한 지점에서 멈추고 context_over_80=true, handoff에 "어디까지 했고 다음에 무엇을 할지"를 적어 반환하라. 아니면 context_over_80=false.'
const CONTEXT_PROPS = {
  context_over_80: { type: 'boolean', description: '컨텍스트 윈도우 80% 이상 사용 여부(자기 판단)' },
  handoff: { type: 'string', description: 'context_over_80이면 어디까지 했고 다음에 할 일. 아니면 빈 문자열' },
}

const GEN_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: '이번 회차에 한 일' },
    changed_files: { type: 'array', items: { type: 'string' } },
    commands: { type: 'array', items: { type: 'string' }, description: '실행한 명령과 결과 요약' },
    compound_refs: { type: 'array', items: { type: 'string' }, description: '참고한 COMPOUND.md 항목 제목' },
    fixes: {
      type: 'array',
      description: '재작업일 때 Finding마다 고친 방법과 원인',
      items: {
        type: 'object',
        properties: { finding: { type: 'string' }, why: { type: 'string' }, how: { type: 'string' } },
        required: ['finding', 'why', 'how'],
      },
    },
    unresolved: { type: 'array', items: { type: 'string' }, description: '구현하지 못했거나 실기기에서만 확인 가능한 항목' },
    ...CONTEXT_PROPS,
  },
  required: ['summary', 'changed_files', 'commands', 'compound_refs', 'fixes', 'unresolved', 'context_over_80', 'handoff'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['PASS', 'FAIL'] },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
          location: { type: 'string' },
          basis: { type: 'string', description: '어긴 기준(문서·절) 또는 기대값' },
          problem: { type: 'string' },
          fix_hint: { type: 'string' },
        },
        required: ['severity', 'location', 'basis', 'problem', 'fix_hint'],
      },
    },
    not_verified: { type: 'array', items: { type: 'string' } },
    report: { type: 'string', description: '에이전트 정의의 반환 형식 그대로 쓴 전체 리뷰(마크다운)' },
    ...CONTEXT_PROPS,
  },
  required: ['verdict', 'findings', 'not_verified', 'report', 'context_over_80', 'handoff'],
}

const EVALUATORS = [
  { type: 'static_reviewer', phase: 'Static review' },
  { type: 'unit_tester', phase: 'Unit test' },
  { type: 'e2e_tester', phase: 'E2E test' },
]

const VERIFY_SCHEMA = {
  type: 'object',
  properties: {
    state: { type: 'string', enum: ['passing', 'active', 'blocked'] },
    complete: { type: 'boolean', description: 'task 완료 선언 여부' },
    reason: { type: 'string', description: '판정 이유. 미완료면 빠진 근거·충족 못 한 기준' },
    missing: { type: 'array', items: { type: 'string' }, description: '다음 회차에 generator가 채울 것' },
    needs_generator: { type: 'boolean', description: '미완료 원인 중 generator가 코드·테스트·문서로 고칠 것이 있는가. 사람 확인·실기기 확인·사용자 결정만 남았으면 false' },
    awaiting: { type: 'array', items: { type: 'string' }, description: '사용자가 해 줘야 하는 것(사람 확인, 아이폰 확인, 결정). 없으면 빈 배열' },
  },
  required: ['state', 'complete', 'reason', 'missing', 'needs_generator', 'awaiting'],
}

const rounds = []
let feedback = userFeedback ? `## 사용자 지적 (반드시 반영)\n${userFeedback}` : null
let result = null
let compound = '기록하지 않음'
const VERIFY_INPUTS = `실기기(아이폰) 확인 결과: ${deviceResults}\n사람 확인 결과(사용자가 직접 보고 시험한 것): ${humanResults}`
const NO_VERIFIER = { state: 'active', complete: false, reason: 'verifier가 결과 없이 끝남', missing: [], needs_generator: false, awaiting: [] }

const historyText = () =>
  rounds
    .map((r) =>
      [
        `# 회차 ${r.loop}`,
        `## generator\n${JSON.stringify(r.generator, null, 2)}`,
        ...(r.reviews ? EVALUATORS.map((ev) => `## ${ev.type}: ${r.reviews[ev.type].verdict}\n${r.reviews[ev.type].report}`) : ['(evaluator 전에 중단)']),
        r.verifier ? `## verifier: ${r.verifier.state}\n${r.verifier.reason}` : '',
      ].join('\n\n'),
    )
    .join('\n\n')

for (let loop = loopsDone + 1; loop <= MAX_LOOPS && !verifyOnly; loop++) {
  const isLast = loop === MAX_LOOPS
  phase('Generate')
  let genPrompt
  if (feedback) {
    genPrompt = `task: ${task}\n회차: ${loop}/${MAX_LOOPS} (재작업)\n\n직전 회차에서 받은 지적을 모두 반영하라. 지적마다 고친 방법과 원인을 fixes에 적어라. 고치지 않는 지적은 근거와 함께 unresolved에 적어라.\n\n${feedback}`
  } else if (resuming) {
    genPrompt = `task: ${task}\n회차: ${loop}/${MAX_LOOPS} (이전 세션에서 컨텍스트 때문에 멈춘 task를 이어서)\n\nPROGRESS.md "진행중"의 인계 기록과 REPORT.md·COMPOUND.md를 읽고, 멈춘 지점부터 이어서 하라.`
  } else {
    genPrompt = `task: ${task}\n회차: ${loop}/${MAX_LOOPS}\n\n이 task를 구현하라.`
  }
  const gen = await agent(genPrompt + CONTEXT_RULE, { agentType: 'generator', phase: 'Generate', label: `generator #${loop}`, schema: GEN_SCHEMA })
  if (!gen) throw new Error(`generator #${loop}가 결과 없이 끝났습니다`)
  const round = { loop, generator: gen, reviews: null, verifier: null }
  rounds.push(round)
  if (gen.context_over_80) {
    result = { status: 'paused', loops: loop - 1, paused_at: `loop ${loop} generator`, handoff: gen.handoff }
    break
  }

  // evaluator 3개는 저장소를 고치지 않으므로 동시에 돌린다(서로의 결과를 보지 않는 독립 리뷰).
  const results = await parallel(EVALUATORS.map((ev) => () =>
    agent(
      `task: ${task}\n회차: ${loop}/${MAX_LOOPS}\n\ngenerator 보고:\n${JSON.stringify(gen, null, 2)}\n\n이 보고는 주장일 뿐이다. 직접 확인해 리뷰하라. 다른 evaluator와 동시에 돈다.${CONTEXT_RULE}`,
      { agentType: ev.type, phase: ev.phase, label: `${ev.type} #${loop}`, schema: REVIEW_SCHEMA },
    ),
  ))
  const reviews = {}
  EVALUATORS.forEach((ev, i) => {
    reviews[ev.type] = results[i] || { verdict: 'FAIL', findings: [], not_verified: ['evaluator가 결과 없이 끝남'], report: '결과 없음', context_over_80: false, handoff: '' }
    log(`#${loop} ${ev.type}: ${reviews[ev.type].verdict} (Findings ${reviews[ev.type].findings.length})`)
  })
  round.reviews = reviews

  const overflow = EVALUATORS.filter((ev) => reviews[ev.type].context_over_80)
  if (overflow.length) {
    // 리뷰가 끝나지 않은 회차라 loop 수에 넣지 않는다(재개하면 이 회차의 generator 결과부터 다시 검증).
    result = {
      status: 'paused',
      loops: loop - 1,
      paused_at: `loop ${loop} ${overflow.map((ev) => ev.type).join(', ')}`,
      handoff: overflow.map((ev) => `${ev.type}: ${reviews[ev.type].handoff}`).join('\n'),
    }
    break
  }

  const failed = EVALUATORS.filter((ev) => reviews[ev.type].verdict !== 'PASS')
  if (failed.length && !isLast) {
    feedback = failed.map((ev) => `## ${ev.type} (FAIL)\n${reviews[ev.type].report}`).join('\n\n')
    continue
  }

  // evaluator가 모두 PASS이거나 마지막 회차: compound → verifier
  const hadFindings = rounds.some((r) => r.reviews && EVALUATORS.some((ev) => r.reviews[ev.type].findings.length))
  if (hadFindings) {
    compound = (await agent(
      `task: ${task}\n지금까지 회차: ${loop}/${MAX_LOOPS}\n\n아래 모든 회차의 generator 보고와 evaluator·verifier 기록을 근거로 COMPOUND.md에 기록하라. 이미 같은 task로 쓴 항목은 다시 쓰지 말고, 새로 해결된 것만 추가하라.\n\n${historyText()}`,
      { agentType: 'compound', phase: 'Compound', label: `compound #${loop}` },
    )) || 'compound가 결과 없이 끝남'
  }

  const stopNote = isLast
    ? `\n\n이번이 마지막(${MAX_LOOPS}회차)이다. generator가 고쳐야 할 것이 남아 passing이 아니면 state를 blocked로 하고(사용자 확인만 남았으면 active + awaiting), REPORT.md 이 task 절에 "중단 사유"(무엇이 끝내 충족되지 않았는지, 시도한 방법, 사용자가 결정·확인할 것)를 적어라.`
    : ''
  const v = await agent(
    `task: ${task}\n현재 시각: ${now} KST\nloop: ${loop}/${MAX_LOOPS}\n이번 회차 evaluator: ${EVALUATORS.map((ev) => `${ev.type} ${reviews[ev.type].verdict}`).join(' / ')}\n${VERIFY_INPUTS}\n\ncompound 결과:\n${compound}\n\n모든 회차 기록:\n${historyText()}${stopNote}`,
    { agentType: 'verifier', phase: 'Verify', label: `verifier #${loop}`, schema: VERIFY_SCHEMA },
  )
  round.verifier = v || NO_VERIFIER
  log(`#${loop} verifier: ${round.verifier.state}${round.verifier.complete ? ' (완료 선언)' : ''}`)

  if (round.verifier.complete && round.verifier.state === 'passing') {
    result = { status: 'passing', loops: loop }
    break
  }
  // 사용자만 할 수 있는 것(사람 확인·실기기·결정)만 남았으면 generator를 다시 돌려도 소용없다 → 멈추고 기다린다.
  if (!round.verifier.needs_generator && round.verifier.state !== 'blocked') {
    result = { status: 'awaiting_user', loops: loop, awaiting: round.verifier.awaiting }
    break
  }
  feedback = `## verifier (${round.verifier.state})\n${round.verifier.reason}\n\n채울 것:\n- ${round.verifier.missing.join('\n- ')}`
}

// 사용자 확인 결과만 받아 verifier부터 다시 판정한다(loop는 돌지 않고, loop 수도 쓰지 않는다).
if (verifyOnly) {
  phase('Verify')
  const v = await agent(
    `task: ${task}\n현재 시각: ${now} KST\n이번 실행은 verify_only다. 구현·리뷰는 이전 실행에서 끝났고, 사용자가 확인 결과를 새로 줬다. task 파일의 evidence, REPORT.md, COMPOUND.md, 남아 있는 스크린샷과 지금 저장소 상태를 근거로 다시 판정하라(verification 커맨드는 직접 재실행).\n${VERIFY_INPUTS}`,
    { agentType: 'verifier', phase: 'Verify', label: 'verifier (verify_only)', schema: VERIFY_SCHEMA },
  )
  rounds.push({ loop: loopsDone, generator: null, reviews: null, verifier: v || NO_VERIFIER })
  const vr = rounds[0].verifier
  log(`verify_only verifier: ${vr.state}${vr.complete ? ' (완료 선언)' : ''}`)
  if (vr.complete && vr.state === 'passing') result = { status: 'passing', loops: loopsDone }
  else if (vr.needs_generator) {
    return { task, status: 'needs_rework', loops: loopsDone, verifier: vr,
      instruction: `generator가 고칠 것이 있다. task-pipeline을 {task: "${task}", loops_done: ${loopsDone}, resume: true}로 다시 실행` }
  } else result = { status: 'awaiting_user', loops: loopsDone, awaiting: vr.awaiting }
}

// 사용자 확인 대기: cleaner는 돌리지 않는다(사람이 비교할 스크린샷 등 보존).
if (result && result.status === 'awaiting_user') {
  log(`사용자 확인 대기: ${result.awaiting.join(' / ')}`)
  return {
    task,
    ...result,
    verifier: rounds[rounds.length - 1].verifier,
    compound,
    instruction: `사용자에게 확인을 요청하고, 결과를 받으면 task-pipeline을 {task: "${task}", verify_only: true, loops_done: ${result.loops}, human_results: "...", device_results: "..."}로 실행`,
  }
}

// 컨텍스트 80% 이상: loop를 멈추고 progress_tracker로 인계한 뒤 끝낸다(cleaner는 돌리지 않음 — 재개에 필요한 파일 보존).
if (result && result.status === 'paused') {
  phase('Handoff')
  log(`컨텍스트 80% 이상(${result.paused_at}) → loop 중단, progress_tracker로 인계`)
  const tracker = await agent(
    `task-pipeline이 컨텍스트 80% 이상으로 멈췄다. PROGRESS.md를 갱신하라.\n현재 시각: ${now} KST\ntask: ${task}\n끝낸 loop: ${result.loops}/${MAX_LOOPS} (멈춘 곳: ${result.paused_at})\n인계 내용:\n${result.handoff}\n\n"진행중"에 이 task와 인계 내용을, "다음 step" 1번에 "새 세션: ./init.sh → task-pipeline {task: \\"${task}\\", loops_done: ${result.loops}, resume: true}"를 적어라. task state는 active 그대로 둔다.\n\n이번 실행 기록:\n${historyText()}`,
    { agentType: 'progress_tracker', phase: 'Handoff', label: 'progress_tracker (handoff)' },
  )
  return {
    task,
    ...result,
    instruction: `컨텍스트 80% 이상으로 중단. 새 세션에서 ./init.sh 실행 후 task-pipeline을 {task: "${task}", loops_done: ${result.loops}, resume: true}로 다시 시작`,
    progress_tracker: tracker,
  }
}

if (!result) {
  log(`${MAX_LOOPS}회 진행해도 verifier passing이 나오지 않음 → 중단. 사유는 REPORT.md`)
  result = { status: 'stopped', loops: MAX_LOOPS }
}

const last = rounds[rounds.length - 1]

phase('Clean')
const CLEAN_SCHEMA = {
  type: 'object',
  properties: {
    exit_ready: { type: 'boolean' },
    checklist: { type: 'array', items: { type: 'object', properties: { item: { type: 'string' }, ok: { type: 'boolean' }, note: { type: 'string' } }, required: ['item', 'ok', 'note'] } },
    quality: { type: 'string' },
    cleaned: { type: 'array', items: { type: 'string' } },
    kept_reason: { type: 'string' },
    periodic_ran: { type: 'boolean' },
    harness_candidates: { type: 'array', items: { type: 'string' } },
  },
  required: ['exit_ready', 'checklist', 'quality', 'cleaned', 'periodic_ran', 'harness_candidates'],
}
const cleaner = await agent(
  `task: ${task}\n현재 시각: ${now} KST\nworkflow 결과: ${result.status} (loop ${result.loops})\nverifier: ${JSON.stringify(last.verifier)}\n\n${result.status === 'passing' ? 'build·test가 통과하면 immediate cleanup까지 하라.' : 'stopped이므로 파일은 지우지 말고 남긴 이유를 적어라.'}`,
  { agentType: 'cleaner', phase: 'Clean', label: 'cleaner', schema: CLEAN_SCHEMA },
)
if (cleaner) log(`cleaner: ${cleaner.exit_ready ? '세션 종료 가능' : '세션 종료 불가'} · ${cleaner.quality}`)

return {
  task,
  ...result,
  instruction: result.status === 'stopped' ? '세션 중단: 다음 task로 넘어가지 말고 REPORT.md 중단 사유를 사용자에게 보고' : '완료: 사용자에게 보고',
  final_evaluators: Object.fromEntries(EVALUATORS.map((ev) => [ev.type, last.reviews ? last.reviews[ev.type].verdict : '없음'])),
  verifier: last.verifier,
  compound,
  cleaner,
}
