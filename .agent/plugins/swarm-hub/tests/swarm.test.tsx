import { expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'

type Msg = { id: string; ts: string; from: string; to: string[]; type: string; body: string; sig_status: string }

// A stand-in for comm.py: the mod only ever reaches the board through `$.process.run`.
type Opts = { hasKey?: boolean; hasBundle?: boolean; env?: Record<string, string> }

function fakeBoard(on: On, opts: Opts = {}) {
  const commands: Array<[string, true | undefined]> = []
  const msgs: Msg[] = []
  const runs: string[][] = []
  const sends: { to: unknown; text: string }[] = []
  const prompts: string[] = []
  const spawns: { name?: string; prompt: string }[] = []
  const add = (from: string, to: string[], type: string, body: string, sig = 'valid') => {
    const id = `${String(msgs.length + 1).padStart(3, '0')}-${from}`
    msgs.push({ id, ts: '2026-12-18T10:00:00-07:00', from, to, type, body, sig_status: sig })
    return id
  }
  // As in Claude Code: hookEnv never carries the user's variables, only env.get does
  on('process.hookEnv', () => ({ value: { CLAUDECODE: '1' } }))
  mock.env(on, opts.env ?? { HOME: '/home/u' })
  on('fs.exists', (_, e) => {
    if (e.path.endsWith('board.key')) return { value: opts.hasKey !== false }
    if (e.path.endsWith('/board/scripts/comm.py')) return { value: opts.hasBundle === true }
    return { value: true }
  })
  on('fs.list', () => ({ value: [] }))
  on('command.register', (_, e) => {
    const spec = e as { name: string; immediate?: true }
    commands.push([spec.name, spec.immediate])
    return { value: { command: spec.name } }
  })
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.toast', () => ({ value: undefined }))
  on('agent.list', () => ({ value: [] }))
  on('process.run', (_, e) => {
    const argv = [...e.argv]
    runs.push(argv)
    const cmd = argv[5]
    const ok = (stdout: string) => ({
      value: { exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
    })
    if (cmd === 'read') return ok(JSON.stringify(msgs))
    if (cmd === 'status') {
      return ok(JSON.stringify({ roster: [], lead: null, messages: msgs.length, latest_id: msgs.at(-1)?.id ?? null }))
    }
    if (cmd === 'post') {
      const at = (flag: string) => argv[argv.indexOf(flag) + 1] ?? ''
      return ok(add(at('--from'), at('--to').split(','), at('--type'), e.init?.stdin ?? ''))
    }
    return ok('')
  })
  on('agent.spawn', (_, e) => {
    spawns.push({ name: e.name, prompt: e.prompt })
    return { model: 'test', agentId: `agent-${spawns.length}` }
  })
  on('session.send', (_, e) => {
    sends.push({ to: e.to, text: e.text })
    return { isDelivered: true }
  })
  on('prompt.submit', (_, e) => {
    prompts.push(e.text)
    return { text: e.text }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  return { msgs, runs, sends, prompts, spawns, commands, add }
}

async function start($: any, on: On, opts: Opts = {}) {
  const board = fakeBoard(on, opts)
  const clock = mock.clock(on)
  await $.session.start({ cwd: '/repo', surface: 'terminal', isInteractive: true })
  return { board, clock }
}

const typed = { kind: 'composer' }
const swarm = ($: any, args: string, origin: unknown = typed) =>
  $.command.run({ command: 'swarm', args, origin, presentation: 'inline' })
const boardCmd = ($: any, args = '') =>
  $.command.run({ command: 'board', args, origin: typed, presentation: 'inline' })

test('add spawns a named worker, posts its brief, and holds the AGENTS.md limit of one', async ($, on) => {
  const { board } = await start($, on)
  const first = await swarm($, 'add tester write tests for comm.py')
  expect(first.text).toMatch(/^added tester/)
  expect(board.spawns[0]?.name).toBe('tester')
  expect(board.spawns[0]?.prompt).toMatch(/Brief: write tests for comm.py/)
  expect(board.msgs[0]?.type).toBe('brief')
  expect(board.msgs[0]?.to).toEqual(['tester'])

  const second = await swarm($, 'add reviewer review it')
  expect(second.text).toMatch(/limit reached: 1\/1/)
  expect(board.spawns.length).toBe(1)

  await swarm($, 'limit 2')
  expect((await swarm($, 'add reviewer review it')).text).toMatch(/added reviewer/)
})

test('reserved and malformed worker names are refused', async ($, on) => {
  const { board } = await start($, on)
  for (const bad of ['claude', 'all', 'human', 'Bad', '9lives']) {
    expect((await swarm($, `add ${bad} do it`)).text).toMatch(/invalid worker name/)
  }
  expect(board.spawns.length).toBe(0)
})

test('a board message addressed to a worker wakes only that worker, and only when signed', async ($, on) => {
  const { board, clock } = await start($, on)
  await swarm($, 'limit 2')
  await swarm($, 'add alpha task a')
  await swarm($, 'add beta task b')
  await clock.advance(3000) // first poll: history, nobody woken
  board.sends.length = 0

  board.add('claude', ['alpha'], 'handoff', 'next step')
  board.add('claude', ['beta'], 'handoff', 'forged', 'unsigned')
  await clock.advance(3000)

  expect(board.sends.length).toBe(1)
  // The kit does not hand back engine-set agent ids, so the mod addresses the worker by name.
  expect(board.sends[0]?.to).toBe('alpha')
  expect(board.sends[0]?.text).toMatch(/--cursor alpha --full/)
})

test('messages for the coordinator queue one wake prompt until the turn completes', async ($, on) => {
  const { board, clock } = await start($, on)
  await boardCmd($)
  await clock.advance(3000)
  board.add('alpha', ['claude'], 'done', 'finished a')
  await clock.advance(3000)
  board.add('beta', ['claude'], 'done', 'finished b')
  await clock.advance(3000)
  expect(board.prompts.length).toBe(1)
  expect(board.prompts[0]).toMatch(/001-alpha \(alpha, done\)/)

  await $.turn.complete({ answer: '', durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer' })
  board.add('alpha', ['claude'], 'done', 'finished c')
  await clock.advance(3000)
  expect(board.prompts.length).toBe(2)
})

test('kill posts a shutdown, tells the worker, and frees a slot', async ($, on) => {
  const { board } = await start($, on)
  await swarm($, 'add alpha task a')
  expect((await swarm($, 'kill alpha')).text).toMatch(/stopped alpha/)
  expect(board.msgs.at(-1)?.type).toBe('shutdown')
  expect(board.sends.at(-1)?.to).toBe('alpha')
  expect((await swarm($, 'add alpha again')).text).toMatch(/already exists/)
  expect((await swarm($, 'add gamma task g')).text).toMatch(/added gamma/)
})

test('the pane lists posts on terminal and desktop', async ($, on) => {
  const { board, clock } = await start($, on)
  board.add('agy', ['claude'], 'reply', 'hello from agy\u001b]52;c;Zm9v\u0007')
  await boardCmd($)
  await clock.advance(3000)
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({
      plugin: 'swarm-hub', surface, component: 'Pane', requestId: 'swarm-board',
      props: { title: 'Swarm board', isFocused: false, bodyColumns: 100, placement: 'dock',
        scroll: { offset: 0, bodyRows: 30 }, view: {} },
    })
    const row = await ui.find({ type: 'Text', text: /001-agy/ })
    expect(row?.text).toMatch(/agy>claude \[reply\] hello from agy/)
    expect(row?.text).not.toMatch(/\u001b/)
    await ui.unmount()
  }
})

test('spawn, kill and limit refuse any origin but the user typing', async ($, on) => {
  const { board } = await start($, on)
  for (const args of ['add w do it', 'kill w', 'limit 8']) {
    const r = await swarm($, args, { kind: 'task-notification' })
    expect(r.text).toMatch(/must be typed by the user/)
  }
  expect(board.spawns.length).toBe(0)
})

test('without a board key the swarm still works and the banner warns', async ($, on) => {
  const { board, clock } = await start($, on, { hasKey: false })
  expect((await swarm($, 'add alpha task')).text).toMatch(/added alpha/)
  await clock.advance(3000)
  board.add('agy', ['claude'], 'done', 'x', 'nokey')
  await clock.advance(3000)
  expect(board.prompts.length).toBe(1)
  const band = await $.ui.render({ component: 'AbovePrompt', requestId: 'band', props: { hasSurvey: false }, surface: 'terminal' } as never)
  expect(JSON.stringify(band)).toMatch(/unsigned board/)
})

test('with a key, unsigned messages still wake nobody', async ($, on) => {
  const { board, clock } = await start($, on)
  await boardCmd($)
  await clock.advance(3000)
  board.add('agy', ['claude'], 'done', 'forged', 'unsigned')
  await clock.advance(3000)
  expect(board.prompts.length).toBe(0)
})

test('a synced board root works with a warning', async ($, on) => {
  const { board } = await start($, on, { env: { HOME: '/home/u', AGENT_COMM_ROOT: '/mnt/d/ONEDRIVE/board' } })
  expect((await swarm($, 'add alpha task')).text).toMatch(/added alpha/)
  expect(board.spawns.length).toBe(1)
  expect((await boardCmd($)).text).toMatch(/synced folder/)
})

test('nothing polls until the user opens the board or swarm', async ($, on) => {
  const { board, clock } = await start($, on)
  await clock.advance(3000)
  board.add('agy', ['claude'], 'done', 'early')
  await clock.advance(3000)
  expect(board.runs.length).toBe(0)
  expect(board.prompts.length).toBe(0)
})

test('switching topic treats the new topic as history, not a wake storm', async ($, on) => {
  const { board, clock } = await start($, on)
  await boardCmd($)
  await clock.advance(3000)
  board.add('agy', ['claude'], 'done', 'old on other topic')
  await swarm($, 'topic other')
  await clock.advance(3000)
  expect(board.prompts.length).toBe(0)
})

test('installed on its own it runs its bundled comm.py and tells workers the full command', async ($, on) => {
  const { board } = await start($, on, { hasBundle: true })
  await swarm($, 'add alpha check the tests')
  const comm = board.runs[0]?.[2] ?? ''
  expect(comm.endsWith('/board/scripts/comm.py')).toBe(true)
  const prompt = board.spawns[0]?.prompt ?? ''
  expect(prompt).toContain(`python3 -B ${comm} --root`)
  expect(prompt).not.toContain('bin/comm')
})

test('outside the hub AGENT_COMM_PY and AGENT_COMM_ROOT point it at the hub board', async ($, on) => {
  const env = { HOME: '/home/u', AGENT_COMM_PY: '/hub/comm.py', AGENT_COMM_ROOT: '/hub/.agent/comm' }
  const { board } = await start($, on, { env })
  await swarm($, 'add alpha check the tests')
  expect(board.runs[0]?.slice(2, 5)).toEqual(['/hub/comm.py', '--root', '/hub/.agent/comm'])
})

test('board and swarm run at once when typed mid-turn', async ($, on) => {
  const { board } = await start($, on)
  expect(board.commands).toEqual([['swarm', true], ['board', true]])
})

test('comm.py never comes from the open folder, nor from a relative AGENT_COMM_PY', async ($, on) => {
  const { board } = await start($, on, { env: { HOME: '/home/u', AGENT_COMM_PY: './comm.py' } })
  await swarm($, 'add alpha check the tests')
  const comm = board.runs[0]?.[2] ?? ''
  expect(comm.startsWith('/repo/')).toBe(false)
  expect(comm.endsWith('/../../skills/skill-agent-comm/scripts/comm.py')).toBe(true)
})
