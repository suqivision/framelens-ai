const ORDERED_FIELDS = [
  ['subject', 'subject'],
  ['framing', 'framing'],
  ['camera angle', 'camera_angle'],
  ['camera movement', 'camera_motion'],
  ['subject movement', 'subject_motion'],
  ['composition', 'composition'],
  ['lens', 'lens'],
  ['lighting', 'lighting'],
  ['palette', 'palette'],
  ['environment', 'environment'],
  ['timing', 'timing'],
  ['continuity', 'continuity'],
  ['avoid', 'avoid'],
]

export function renderUniversalPrompt(fields = {}) {
  return ORDERED_FIELDS
    .map(([label, key]) => {
      const value = fields?.[key]
      return typeof value === 'string' && value.trim() ? `${label}: ${value.trim()}` : null
    })
    .filter(Boolean)
    .join(', ')
}
