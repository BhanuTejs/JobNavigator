export function experienceLabel(job) {
  const minimum = job.experience_min
  const kind = job.experience_type

  if (minimum == null) return 'Experience unknown · review'

  if (minimum === 0 && job.experience_max == null && kind === 'required')
    return 'No experience required · high priority'

  const years = job.experience_max != null
    ? `${minimum}–${job.experience_max}`
    : `${minimum}+`

  const type = kind === 'required' ? 'required'
    : kind === 'preferred' ? 'preferred'
    : kind === 'flexible' ? 'or equivalent'
    : 'unclassified'

  const priority = minimum <= 3 ? 'high priority'
    : minimum === 4 ? 'manual review'
    : kind === 'required' ? 'low priority'
    : 'manual review'

  return `${years} years ${type} · ${priority}`
}

export function experienceThreshold(filters, key, value) {
  const number = Number(value)
  if (value !== '' && !Number.isFinite(number)) return {}
  const next = value === '' ? '' : String(Math.max(0, Math.min(40, Math.trunc(number))))
  const other = key === 'min_experience' ? 'max_experience' : 'min_experience'
  const patch = { [key]: next, experience_priority: '', unknown_experience_only: false }
  if (next !== '' && filters[other] !== '' &&
      (key === 'min_experience' ? Number(next) > Number(filters[other]) : Number(next) < Number(filters[other]))) {
    patch[other] = next
  }
  return patch
}
