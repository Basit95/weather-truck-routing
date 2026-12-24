import type { ImageSource, Map } from 'maplibre-gl'
import { useEffect, useMemo, useState } from 'react'
import { fetchHeatmap } from '../api'
import { formatTime } from '../format'
import {
  buildGrid,
  type Condition,
  drawHeatmap,
  gridCorners,
  scoresAt,
} from '../heatmap'
import type { HeatmapData, Plan } from '../types'

const CONDITIONS: { id: Condition; label: string }[] = [
  { id: 'all', label: 'Overall' },
  { id: 'wind', label: 'Wind' },
  { id: 'rain', label: 'Rain' },
  { id: 'snow', label: 'Snow' },
]
const LAST_HOUR = 48
const HOURS_PER_SECOND = 4

interface Props {
  map: Map
  plan: Plan
}

export function Heatmap({ map, plan }: Props) {
  const [loaded, setLoaded] = useState<{ plan: Plan; data: HeatmapData } | null>(null)
  const [error, setError] = useState('')
  const [condition, setCondition] = useState<Condition>('all')
  const [hour, setHour] = useState(0)
  const [playing, setPlaying] = useState(false)
  const grid = useMemo(() => buildGrid(plan.corridor), [plan])
  // Right after a new search, the loaded data still belongs to the old plan.
  const data = loaded?.plan === plan ? loaded.data : null

  // Load all 49 hours at once, so moving the slider never waits for the network.
  useEffect(() => {
    const controller = new AbortController()
    fetchHeatmap(plan, controller.signal)
      .then((data) => setLoaded({ plan, data }))
      .catch((problem: Error) => {
        if (!controller.signal.aborted) setError(problem.message)
      })
    return () => {
      controller.abort()
      setError('')
      setHour(0)
      setPlaying(false)
    }
  }, [plan])

  useEffect(() => {
    map.setLayoutProperty('heatmap', 'visibility', data ? 'visible' : 'none')
  }, [map, data])

  useEffect(() => {
    if (!data) return
    const image = drawHeatmap(grid, scoresAt(data, condition, hour))
    map
      .getSource<ImageSource>('heatmap')!
      .updateImage({ image, coordinates: gridCorners(grid) })
  }, [map, grid, data, condition, hour])

  const finished = hour >= LAST_HOUR
  const isPlaying = playing && !finished

  // Play: move the hour a little on every screen frame.
  useEffect(() => {
    if (!isPlaying) return
    let last: number | undefined
    let frame = requestAnimationFrame(function tick(now) {
      // The first frame only sets the start time.
      const passed = ((now - (last ?? now)) / 1000) * HOURS_PER_SECOND
      last = now
      setHour((current) => Math.min(current + passed, LAST_HOUR))
      frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [isPlaying])

  function togglePlay() {
    if (finished) setHour(0)
    setPlaying(!isPlaying)
  }

  if (error) return <div className="heatmap-panel error">Heatmap: {error}</div>
  if (!data) return <div className="heatmap-panel">Loading the 48 hour forecast…</div>

  const time = new Date(Date.parse(plan.departure) + Math.round(hour) * 3_600_000)
  const timeLabel = `${formatTime(time.toISOString())}, ${Math.round(hour)} h after departure`

  return (
    <div className="heatmap-panel">
      <div className="conditions" role="group" aria-label="Heatmap shows">
        {CONDITIONS.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            aria-pressed={condition === id}
            onClick={() => setCondition(id)}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="timeline">
        <button type="button" className="play" onClick={togglePlay}>
          {isPlaying ? 'Pause' : 'Play'}
        </button>
        <input
          type="range"
          min={0}
          max={LAST_HOUR}
          step={0.1}
          value={hour}
          aria-label="Forecast hour"
          aria-valuetext={timeLabel}
          onChange={(event) => {
            setPlaying(false)
            setHour(Number(event.target.value))
          }}
        />
      </div>
      <p>{timeLabel}</p>
    </div>
  )
}