import { useState } from 'react'
import { toInputValue } from '../format'
import type { Place, Trip } from '../types'
import { PlaceInput } from './PlaceInput'

const INTERVALS = [10, 25, 50]

interface Props {
  loading: boolean
  onSubmit: (trip: Trip) => void
}

export function TripForm({ loading, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departure, setDeparture] = useState(() => toInputValue(new Date()))
  const [load, setLoad] = useState('42000')
  const [intervalMiles, setIntervalMiles] = useState(25)
  const [error, setError] = useState('')

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!origin || !destination) {
      setError('Choose the origin and destination from the list.')
      return
    }
    setError('')
    onSubmit({
      origin,
      destination,
      // The input is in the driver's local time. toISOString converts it to UTC.
      departure: new Date(departure).toISOString(),
      loadLb: Number(load),
      intervalMiles,
    })
  }

  return (
    <form className="trip-form" onSubmit={handleSubmit}>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />

      <div className="row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            required
            value={departure}
            onChange={(event) => setDeparture(event.target.value)}
          />
        </div>
        <div className="field load">
          <label htmlFor="load">Load (lb)</label>
          <input
            id="load"
            type="number"
            required
            min={0}
            max={80000}
            value={load}
            onChange={(event) => setLoad(event.target.value)}
          />
        </div>
      </div>

      <fieldset>
        <legend>Check weather every</legend>
        {INTERVALS.map((miles) => (
          <label key={miles}>
            <input
              type="radio"
              name="interval"
              checked={intervalMiles === miles}
              onChange={() => setIntervalMiles(miles)}
            />
            <span>{miles} miles</span>
          </label>
        ))}
      </fieldset>

      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={loading}>
        {loading ? 'Checking roads and weather…' : 'Find safest route'}
      </button>
    </form>
  )
}