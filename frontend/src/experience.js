export function experienceLabel(job) {
  const minimum = job.experience_min
  if (minimum == null) return 'Experience unknown · review'
  if (minimum === 0 && job.experience_max == null) return 'No experience required · high priority'
  const years = job.experience_max != null ? `${minimum}–${job.experience_max}` : `${minimum}+`
  const priority = minimum <= 2 ? 'high priority' : minimum === 3 ? 'consider' : minimum === 4 ? 'manual review' : '5+ requirement'
  return `${years} years · ${priority}`
}

// Keep the custom bounds ordered as either input changes, without a transient
// invalid API request. Empty inputs remove that bound.
export function experienceThreshold(filters, key, value) {
  const number = Number(value)
  if (value !== '' && !Number.isFinite(number)) return {}
  const next = value === '' ? '' : String(Math.max(0, Math.min(40, Math.trunc(number))))
  const other = key === 'min_experience' ? 'max_experience' : 'min_experience'
  const patch = { [key]: next, unknown_experience_only: false }
  if (next !== '' && filters[other] !== '' &&
      (key === 'min_experience' ? Number(next) > Number(filters[other]) : Number(next) < Number(filters[other]))) {
    patch[other] = next
  }
  return patch
}
