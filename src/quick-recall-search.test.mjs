import test from 'node:test'
import assert from 'node:assert/strict'
import { searchQuickRecall } from './quick-recall-search.mjs'

test('Quick Recall uses the fast keyword path when semantic indexing is unavailable', async () => {
  const calls = []
  const keyword = [{ file_id: 1 }]
  const api = {
    async searchFiles() { calls.push('keyword'); return keyword },
    async hybridSearch() { calls.push('hybrid'); return [{ file_id: 2 }] },
  }
  const updates = []

  assert.deepEqual(await searchQuickRecall(api, 'notes', false, (rows, stage) => updates.push([stage, rows])), keyword)
  assert.deepEqual(calls, ['keyword'])
  assert.deepEqual(updates, [['keyword', keyword]])
})

test('Quick Recall shows keyword results immediately and upgrades to hybrid results', async () => {
  const calls = []
  const keyword = [{ file_id: 1 }]
  const hybrid = [{ file_id: 2 }]
  const api = {
    async searchFiles() { calls.push('keyword'); return keyword },
    async hybridSearch() { calls.push('hybrid'); return hybrid },
  }
  const updates = []

  assert.deepEqual(await searchQuickRecall(api, 'remembered meeting', true, (rows, stage) => updates.push([stage, rows])), hybrid)
  assert.deepEqual(calls, ['keyword', 'hybrid'])
  assert.deepEqual(updates, [['keyword', keyword], ['hybrid', hybrid]])
})

test('Quick Recall preserves keyword results if semantic retrieval fails', async () => {
  const keyword = [{ file_id: 1 }]
  const api = {
    async searchFiles() { return keyword },
    async hybridSearch() { throw new Error('optional local model unavailable') },
  }
  const updates = []

  assert.deepEqual(await searchQuickRecall(api, 'notes', true, (rows, stage) => updates.push([stage, rows])), keyword)
  assert.deepEqual(updates, [['keyword', keyword]])
})
