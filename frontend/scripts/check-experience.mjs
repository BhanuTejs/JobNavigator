import { test } from 'node:test'
import assert from 'node:assert/strict'
import { experienceLabel, experienceThreshold } from '../src/experience.js'

test('range priority uses minimum, including zero', () => {
  assert.equal(experienceLabel({experience_min: 0, experience_max: 5}), '0–5 years · high priority')
  assert.match(experienceLabel({experience_min: 3, experience_max: 8}), /consider/)
  assert.match(experienceLabel({experience_min: 4}), /manual review/)
  assert.match(experienceLabel({experience_min: 5}), /5\+ requirement/)
})
test('missing experience is reviewable and never invented', () => {
  assert.equal(experienceLabel({}), 'Experience unknown · review')
  assert.equal(experienceLabel({experience_min: null, experience_max: 5}), 'Experience unknown · review')
})

test('explicit no-experience requirement is distinct from unknown', () => {
  assert.equal(experienceLabel({experience_min: 0}), 'No experience required · high priority')
})

test('custom thresholds clamp, allow clearing, and keep bounds ordered', () => {
  const filters = { min_experience: '0', max_experience: '2' }
  assert.deepEqual(experienceThreshold(filters, 'min_experience', '5'), {min_experience: '5', max_experience: '5', unknown_experience_only: false})
  assert.equal(experienceThreshold(filters, 'max_experience', '99').max_experience, '40')
  assert.equal(experienceThreshold(filters, 'min_experience', '-1').min_experience, '0')
  assert.equal(experienceThreshold(filters, 'max_experience', '').max_experience, '')
  assert.deepEqual(experienceThreshold(filters, 'max_experience', 'bad'), {})
})
