export const LEVELS = [
  { name: 'Low', color: '#2f9e6e' },
  { name: 'Moderate', color: '#e0b012' },
  { name: 'High', color: '#ee7a1c' },
  { name: 'Severe', color: '#cf2e2e' },
  { name: 'No Travel', color: '#5a1b66' },
]

export function formatTime(iso: string) {
  return new Date(iso).toLocaleString('en-US', {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatHours(hours: number) {
  const minutes = Math.round(hours * 60)
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

/** A date in the format that <input type="datetime-local"> needs. */
export function toInputValue(date: Date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}