// These match the JSON that Django returns.

export type Level = 0 | 1 | 2 | 3 | 4

export interface Place {
  label: string
  county: string
  lat: number
  lng: number
}

export interface Trip {
  origin: Place
  destination: Place
  departure: string
  loadLb: number
  intervalMiles: number
}

export interface Checkpoint {
  mile: number
  lat: number
  lng: number
  eta: string
  weather: { wind: number; gust: number; rain: number; snow: number }
  level: Level
  levels: { wind: Level; rain: Level; snow: Level }
}

export interface Segment {
  level: Level
  miles: number
  path: [number, number][]
}

export interface RouteOption {
  id: number
  name: string
  summary: {
    miles: number
    hours: number
    arrival: string
    miles_by_level: number[]
    average_risk: number
    worst_level: Level
  }
  checkpoints: Checkpoint[]
  segments: Segment[]
}

export interface Plan {
  departure: string
  load_lb: number
  recommended_id: number
  safe_to_travel: boolean
  reason: string
  routes: RouteOption[]
  corridor: Corridor
}

/** The grid of places that the heatmap covers. Points are [lat, lng]. */
export interface Corridor {
  step: number
  points: [number, number][]
}

/** Scores from 0 to 4 for each point, and for each hour from 0 to 48. */
export interface HeatmapData {
  wind: number[][]
  rain: number[][]
  snow: number[][]
}