const test = require('node:test')
const assert = require('node:assert/strict')
const { canOpenIndexedFile } = require('./file-policy.cjs')

test('allows supported document and media types', () => {
  for (const extension of ['pdf', '.PDF', 'docx', 'epub', 'jpg', 'mp4']) assert.equal(canOpenIndexedFile(extension), true)
})

test('rejects executable, script, shortcut, and unknown types', () => {
  for (const extension of ['exe', 'msi', 'bat', 'cmd', 'ps1', 'py', 'js', 'lnk', 'url', 'unknown']) assert.equal(canOpenIndexedFile(extension), false)
  assert.equal(canOpenIndexedFile(null), false)
})
