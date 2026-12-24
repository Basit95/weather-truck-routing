import type { HeatmapData, Place, Plan, Trip } from './types'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options)
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    throw new Error(data?.error ?? 'The server did not respond. Please try again.')
  }
  return data
}

export async function searchPlaces(query: string, signal: AbortSignal) {
  const url = `/api/places?q=${encodeURIComponent(query)}`
  const data = await request<{ places: Place[] }>(url, { signal })
  return data.places
}

export function fetchPlan(trip: Trip) {
  return request<Plan>('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      origin_lat: trip.origin.lat,
      origin_lng: trip.origin.lng,
      destination_lat: trip.destination.lat,
      destination_lng: trip.destination.lng,
      departure: trip.departure,
      load_lb: trip.loadLb,
      interval_miles: trip.intervalMiles,
    }),
  })
}

export function fetchHeatmap(plan: Plan, signal: AbortSignal) {
  return request<HeatmapData>('/api/heatmap', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      points: plan.corridor.points,
      departure: plan.departure,
      load_lb: plan.load_lb,
    }),
    signal,
  })
}