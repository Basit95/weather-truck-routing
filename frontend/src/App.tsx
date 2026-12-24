import { useState } from 'react'
import { fetchPlan } from './api'
import { RouteCard } from './components/RouteCard'
import { TripForm } from './components/TripForm'
import { RouteMap } from './components/RouteMap'
import type { Plan, Trip } from './types'

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null)
  const [selectedId, setSelectedId] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(trip: Trip) {
    setLoading(true)
    setError('')
    try {
      const newPlan = await fetchPlan(trip)
      setPlan(newPlan)
      setSelectedId(newPlan.recommended_id)
    } catch (problem) {
      setPlan(null)
      setError((problem as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <aside>
        <header>
          <h1>Weather-Aware Truck Routing</h1>
        </header>
        <TripForm loading={loading} onSubmit={handleSubmit} />
        {error && <p className="error">{error}</p>}

        {plan && (
          <section className="results">
            <p className={plan.safe_to_travel ? 'reason' : 'reason warning'}>
              {plan.reason}
            </p>
            {plan.routes.map((route) => (
              <RouteCard
                key={route.id}
                route={route}
                recommended={plan.safe_to_travel && route.id === plan.recommended_id}
                selected={route.id === selectedId}
                onSelect={() => setSelectedId(route.id)}
              />
            ))}
          </section>
        )}
      </aside>
      <main>
        <RouteMap plan={plan} selectedId={selectedId} onSelect={setSelectedId} />
      </main>
    </div>
  )
}