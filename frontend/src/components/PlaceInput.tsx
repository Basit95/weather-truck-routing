import { useEffect, useId, useState } from 'react'
import { searchPlaces } from '../api'
import type { Place } from '../types'

interface Props {
  label: string
  value: Place | null
  onChange: (place: Place | null) => void
}

export function PlaceInput({ label, value, onChange }: Props) {
  const id = useId()
  const [text, setText] = useState(value?.label ?? '')
  const [results, setResults] = useState<Place[]>([])
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [message, setMessage] = useState('')

  useEffect(() => {
    const query = text.trim()
    if (value || query.length < 2) return

    // Wait until typing stops, and drop the answer to an older search.
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const places = await searchPlaces(query, controller.signal)
        setResults(places)
        setActive(0)
        setMessage(places.length ? '' : 'No US city found with that name.')
      } catch (error) {
        if (!controller.signal.aborted) setMessage((error as Error).message)
      }
    }, 300)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [text, value])

  function type(newText: string) {
    setText(newText)
    setResults([])
    setMessage('')
    setOpen(true)
    onChange(null)
  }

  function choose(place: Place) {
    setText(place.label)
    setOpen(false)
    onChange(place)
  }

  function handleKey(event: React.KeyboardEvent) {
    if (!showList) return
    if (event.key === 'ArrowDown') setActive((active + 1) % results.length)
    else if (event.key === 'ArrowUp')
      setActive((active - 1 + results.length) % results.length)
    else if (event.key === 'Enter') choose(results[active])
    else if (event.key === 'Escape') setOpen(false)
    else return
    event.preventDefault()
  }

  const showList = open && results.length > 0

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder="City or ZIP code"
        autoComplete="off"
        role="combobox"
        aria-expanded={showList}
        aria-controls={`${id}-list`}
        aria-activedescendant={showList ? `${id}-${active}` : undefined}
        onChange={(event) => type(event.target.value)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={handleKey}
      />
      {showList && (
        <ul id={`${id}-list`} role="listbox">
          {results.map((place, index) => (
            <li
              key={`${place.lat},${place.lng}`}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === active}
              // mousedown runs before blur, so the list is still open.
              onMouseDown={() => choose(place)}
              onMouseEnter={() => setActive(index)}
            >
              {place.label}
              <span>{place.county}</span>
            </li>
          ))}
        </ul>
      )}
      {open && message && <p className="hint">{message}</p>}
    </div>
  )
}