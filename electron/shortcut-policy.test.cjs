const test = require('node:test')
const assert = require('node:assert/strict')
const { DEFAULT_QUICK_RECALL_SHORTCUT, isValidShortcut, registerQuickRecallShortcut } = require('./shortcut-policy.cjs')

test('validates distinct shortcut modifiers and a supported key', () => {
  assert.equal(isValidShortcut(DEFAULT_QUICK_RECALL_SHORTCUT), true)
  assert.equal(isValidShortcut('Control+Control+Space'), false)
  assert.equal(isValidShortcut('Space'), false)
  assert.equal(isValidShortcut('Control+Shift+F12'), true)
  assert.equal(isValidShortcut('Control+Shift+F13'), false)
})

test('registers a replacement before unregistering the existing shortcut', () => {
  const calls = []
  const shortcuts = new Set(['Control+Shift+Space'])
  const globalShortcut = {
    register(value) { calls.push(`register:${value}`); shortcuts.add(value); return true },
    unregister(value) { calls.push(`unregister:${value}`); shortcuts.delete(value) },
  }

  const result = registerQuickRecallShortcut(globalShortcut, 'Alt+Shift+R', () => {}, 'Control+Shift+Space')

  assert.deepEqual(result, { registered: true, shortcut: 'Alt+Shift+R', fallback: false })
  assert.deepEqual(calls, ['register:Alt+Shift+R', 'unregister:Control+Shift+Space'])
  assert.deepEqual([...shortcuts], ['Alt+Shift+R'])
})

test('a shortcut conflict keeps the existing shortcut registered', () => {
  const calls = []
  const globalShortcut = {
    register(value) { calls.push(`register:${value}`); return false },
    unregister(value) { calls.push(`unregister:${value}`) },
  }

  const result = registerQuickRecallShortcut(globalShortcut, 'Alt+Shift+R', () => {}, 'Control+Shift+Space')

  assert.deepEqual(result, { registered: false, shortcut: 'Control+Shift+Space', fallback: false })
  assert.deepEqual(calls, ['register:Alt+Shift+R'])
})

test('startup falls back to the default shortcut when a saved shortcut is invalid or busy', () => {
  const calls = []
  const globalShortcut = {
    register(value) { calls.push(value); return value === DEFAULT_QUICK_RECALL_SHORTCUT },
    unregister() {},
  }

  const result = registerQuickRecallShortcut(globalShortcut, 'invalid', () => {}, null, true)

  assert.deepEqual(result, { registered: true, shortcut: DEFAULT_QUICK_RECALL_SHORTCUT, fallback: true })
  assert.deepEqual(calls, [DEFAULT_QUICK_RECALL_SHORTCUT])
})
