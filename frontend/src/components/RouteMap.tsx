import type { Feature, FeatureCollection } from 'geojson'
import {
  type FilterSpecification,
  type GeoJSONSource,
  LngLatBounds,
  Map,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useEffect, useRef, useState } from 'react'
import { formatTime, LEVELS } from '../format'
import type { Checkpoint, Plan } from '../types'
import { Heatmap } from './Heatmap'

// The map prepares its tiles in a background thread, so the page stays smooth.
setWorkerUrl(workerUrl)

const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'
const USA: [number, number] = [-96, 38.5]
// The heatmap starts as one see-through pixel. Heatmap.tsx draws the real image.
const BLANK_IMAGE = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

interface Props {
  plan: Plan | null
  selectedId: number
  onSelect: (id: number) => void
}

export function RouteMap({ plan, selectedId, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const popup = useRef<Popup | null>(null)
  const [map, setMap] = useState<Map | null>(null)

  // Create the map once.
  useEffect(() => {
    const newMap = new Map({
      container: container.current!,
      style: MAP_STYLE,
      center: USA,
      zoom: 3.5,
    })
    newMap.addControl(new NavigationControl({ showCompass: false }))
    newMap.on('load', () => {
      addLayers(newMap)
      setMap(newMap)
    })
    return () => {
      setMap(null)
      newMap.remove()
    }
  }, [])

  // A new plan: draw its routes and zoom to them.
  useEffect(() => {
    if (!map) return
    map.getSource<GeoJSONSource>('segments')!.setData(plan ? segmentsData(plan) : EMPTY)
    map
      .getSource<GeoJSONSource>('checkpoints')!
      .setData(plan ? checkpointsData(plan) : EMPTY)
    if (!plan) {
      map.setLayoutProperty('heatmap', 'visibility', 'none')
      return
    }

    const stops = plan.routes[0].checkpoints
    const pins = [
      addPin(map, 'A', stops[0]),
      addPin(map, 'B', stops[stops.length - 1]),
    ]

    const bounds = new LngLatBounds()
    for (const route of plan.routes) {
      for (const segment of route.segments) {
        for (const point of segment.path) bounds.extend(point)
      }
    }
    // Extra room for the legend at the top and the heatmap controls at the bottom.
    map.fitBounds(bounds, { padding: { top: 100, right: 50, bottom: 170, left: 50 } })
    return () => pins.forEach((pin) => pin.remove())
  }, [map, plan])

  // Another route selected: only the filters change, the data stays on the map.
  useEffect(() => {
    if (!map) return
    const isSelected: FilterSpecification = ['==', ['get', 'routeId'], selectedId]
    map.setFilter('other-routes', ['!=', ['get', 'routeId'], selectedId])
    map.setFilter('selected-outline', isSelected)
    map.setFilter('selected-route', isSelected)
    map.setFilter('checkpoints', isSelected)
    popup.current?.remove()
  }, [map, selectedId, plan])

  // Clicks on routes and checkpoints.
  useEffect(() => {
    if (!map) return
    const subscriptions = [
      map.on('click', 'other-routes', (event) => {
        // A checkpoint on top of the line wins the click.
        const layers = ['checkpoints']
        if (map.queryRenderedFeatures(event.point, { layers }).length) return
        onSelect(event.features![0].properties.routeId)
      }),
      map.on('click', 'checkpoints', (event) => {
        const { lng, lat, html } = event.features![0].properties
        popup.current?.remove()
        popup.current = new Popup({ offset: 10 })
          .setLngLat([lng, lat])
          .setHTML(html)
          .addTo(map)
      }),
      ...['other-routes', 'checkpoints'].flatMap((layer) => [
        map.on('mouseenter', layer, () => {
          map.getCanvas().style.cursor = 'pointer'
        }),
        map.on('mouseleave', layer, () => {
          map.getCanvas().style.cursor = ''
        }),
      ]),
    ]
    return () => subscriptions.forEach((subscription) => subscription.unsubscribe())
  }, [map, onSelect])

  return (
    <>
      <div ref={container} className="map" />
      <ul className="legend" aria-label="Risk levels">
        {LEVELS.map((level) => (
          <li key={level.name}>
            <i style={{ background: level.color }} />
            {level.name}
          </li>
        ))}
      </ul>
      {map && plan && <Heatmap map={map} plan={plan} />}
    </>
  )
}

function addLayers(map: Map) {
  map.addSource('segments', { type: 'geojson', data: EMPTY })
  map.addSource('checkpoints', { type: 'geojson', data: EMPTY })

  // Routes go under the first text layer, so city names stay readable.
  const firstText = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
  map.addSource('heatmap', {
    type: 'image',
    url: BLANK_IMAGE,
    coordinates: [[-1, 1], [1, 1], [1, -1], [-1, -1]],
  })
  map.addLayer(
    {
      id: 'heatmap',
      type: 'raster',
      source: 'heatmap',
      paint: { 'raster-fade-duration': 0 },
    },
    firstText,
  )
  const layout = { 'line-cap': 'round', 'line-join': 'round' } as const

  map.addLayer(
    {
      id: 'other-routes',
      type: 'line',
      source: 'segments',
      paint: { 'line-color': ['get', 'color'], 'line-width': 5, 'line-opacity': 0.75 },
    },
    firstText,
  )
  map.addLayer(
    {
      id: 'selected-outline',
      type: 'line',
      source: 'segments',
      layout,
      paint: { 'line-color': '#10282d', 'line-width': 9 },
    },
    firstText,
  )
  map.addLayer(
    {
      id: 'selected-route',
      type: 'line',
      source: 'segments',
      layout,
      paint: { 'line-color': ['get', 'color'], 'line-width': 5 },
    },
    firstText,
  )
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    paint: {
      'circle-radius': 6,
      'circle-color': ['get', 'color'],
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 2,
    },
  })
}

function segmentsData(plan: Plan): FeatureCollection {
  const features = plan.routes.flatMap((route) =>
    route.segments.map(
      (segment): Feature => ({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: segment.path },
        properties: { routeId: route.id, color: LEVELS[segment.level].color },
      }),
    ),
  )
  return { type: 'FeatureCollection', features }
}

function checkpointsData(plan: Plan): FeatureCollection {
  const features = plan.routes.flatMap((route) =>
    route.checkpoints.map(
      (stop): Feature => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [stop.lng, stop.lat] },
        properties: {
          routeId: route.id,
          color: LEVELS[stop.level].color,
          lng: stop.lng,
          lat: stop.lat,
          html: popupHtml(stop),
        },
      }),
    ),
  )
  return { type: 'FeatureCollection', features }
}

function popupHtml({ mile, eta, level, levels, weather }: Checkpoint) {
  const rows = [
    ['Wind', `${weather.wind} mph`, levels.wind],
    ['Rain', `${weather.rain} in/hr`, levels.rain],
    ['Snow', `${weather.snow} in/hr`, levels.snow],
  ] as const
  return `
    <strong>${LEVELS[level].name} risk</strong>
    <p>Mile ${Math.round(mile)}, ETA ${formatTime(eta)}</p>
    <table>
      ${rows
        .map(
          ([name, value, rowLevel]) => `
            <tr>
              <th>${name}</th>
              <td>${value}</td>
              <td><i style="background:${LEVELS[rowLevel].color}"></i>${LEVELS[rowLevel].name}</td>
            </tr>`,
        )
        .join('')}
    </table>
    <p>Gusts up to ${weather.gust} mph</p>`
}

function addPin(map: Map, letter: string, stop: Checkpoint) {
  const element = document.createElement('div')
  element.className = 'pin'
  element.textContent = letter
  return new Marker({ element, anchor: 'bottom', offset: [0, -10] })
    .setLngLat([stop.lng, stop.lat])
    .addTo(map)
}