import assert from 'node:assert/strict'
import test from 'node:test'
import { findNaturalSearchCategory } from './natural-search-category.mjs'

test('interprets presentation and remembered document queries as type filters', () => {
  assert.deepEqual(findNaturalSearchCategory('Find the presentation with a blue background'), {
    category: 'Presentation', phrase: 'presentation',
  })
  assert.deepEqual(findNaturalSearchCategory('Find the document about machine learning'), {
    category: 'Document', phrase: 'document ',
  })
})

test('leaves content descriptions alone when no file type is expressed', () => {
  assert.equal(findNaturalSearchCategory('Find machine learning notes from last month'), null)
})
