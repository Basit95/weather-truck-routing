import { formatHours, formatTime, LEVELS } from '../format'
import type { RouteOption } from '../types'

interface Props {
  route: RouteOption
  recommended: boolean
  selected: boolean
  onSelect: () => void
}

export function RouteCard({ route, recommended, selected, onSelect }: Props) {
  const { summary, segments } = route
  const milesByLevel = LEVELS.map((level, index) => ({
    ...level,
    miles: summary.miles_by_level[index],
  })).filter((level) => level.miles > 0)

  return (
    <button
      type="button"
      className={`route-card ${selected ? 'selected' : ''}`}
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span className="route-top">
        <strong>{route.name}</strong>
        {recommended && <em>Recommended</em>}
      </span>
      <span className="route-numbers">
        <b>{formatHours(summary.hours)}</b>
        <span>{Math.round(summary.miles)} mi</span>
        <span>Arrives {formatTime(summary.arrival)}</span>
      </span>

      {/* The trip from start to end, coloured by risk. */}
      <span className="risk-strip" aria-hidden="true">
        {segments.map((segment, index) => (
          <i
            key={index}
            style={{ flexGrow: segment.miles, background: LEVELS[segment.level].color }}
          />
        ))}
      </span>

      <span className="route-levels">
        {milesByLevel.map((level) => (
          <span key={level.name}>
            <i style={{ background: level.color }} />
            {level.name} {Math.round(level.miles)} mi
          </span>
        ))}
        <span className="average">Average risk {summary.average_risk.toFixed(1)}</span>
      </span>
    </button>
  )
}