const DEFAULT_QUICK_RECALL_SHORTCUT = 'CommandOrControl+Shift+Space'

function isValidShortcut(value) {
  if (typeof value !== 'string') return false
  const parts = value.trim().split('+')
  if (parts.length < 2 || parts.length > 4) return false
  const modifiers = parts.slice(0, -1).map(part => part.toLocaleLowerCase())
  const allowedModifiers = new Set(['commandorcontrol', 'control', 'alt', 'shift', 'super'])
  if (modifiers.some(part => !allowedModifiers.has(part)) || new Set(modifiers).size !== modifiers.length) return false
  const key = parts.at(-1)
  return /^[a-z0-9]$/i.test(key) || /^Space$/i.test(key) || /^F(?:[1-9]|1[0-2])$/i.test(key)
}

function registerQuickRecallShortcut(globalShortcut, requested, callback, previous = null, allowFallback = false) {
  const candidate = isValidShortcut(requested) ? requested.trim() : DEFAULT_QUICK_RECALL_SHORTCUT
  if (candidate === previous) return { registered: true, shortcut: candidate, fallback: false }

  try {
    if (globalShortcut.register(candidate, callback)) {
      if (previous) globalShortcut.unregister(previous)
      return { registered: true, shortcut: candidate, fallback: candidate !== requested }
    }
  } catch {}

  if (allowFallback && candidate !== DEFAULT_QUICK_RECALL_SHORTCUT) {
    try {
      if (globalShortcut.register(DEFAULT_QUICK_RECALL_SHORTCUT, callback)) {
        if (previous) globalShortcut.unregister(previous)
        return { registered: true, shortcut: DEFAULT_QUICK_RECALL_SHORTCUT, fallback: true }
      }
    } catch {}
  }
  return { registered: false, shortcut: previous || DEFAULT_QUICK_RECALL_SHORTCUT, fallback: false }
}

module.exports = { DEFAULT_QUICK_RECALL_SHORTCUT, isValidShortcut, registerQuickRecallShortcut }
