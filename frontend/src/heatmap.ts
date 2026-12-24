import { LEVELS } from './format'
import type { Corridor, HeatmapData } from './types'

export type Condition = 'all' | 'wind' | 'rain' | 'snow'

const PIXELS_PER_CELL = 8

// Colour for each score from 0 to 4, prepared once in steps of 0.02.
const COLORS = Array.from({ length: 201 }, (_, index) => colorFor(index / 50))

export interface Grid {
  step: number
  firstRow: number
  firstColumn: number
  rows: number
  columns: number
  /** Which corridor point is in each cell, or -1 for none. */
  cells: Int32Array
}

/** Put the corridor points into a grid, with one empty cell around the edge. */
export function buildGrid({ step, points }: Corridor): Grid {
  const rowOf = points.map(([lat]) => Math.round(lat / step))
  const columnOf = points.map(([, lng]) => Math.round(lng / step))
  const firstRow = Math.min(...rowOf) - 1
  const firstColumn = Math.min(...columnOf) - 1
  const rows = Math.max(...rowOf) - firstRow + 2
  const columns = Math.max(...columnOf) - firstColumn + 2

  const cells = new Int32Array(rows * columns).fill(-1)
  points.forEach((_, index) => {
    cells[(rowOf[index] - firstRow) * columns + columnOf[index] - firstColumn] = index
  })
  return { step, firstRow, firstColumn, rows, columns, cells }
}

/** The four corners of the image, as the map library wants them. */
export function gridCorners(grid: Grid) {
  const south = grid.firstRow * grid.step
  const north = (grid.firstRow + grid.rows - 1) * grid.step
  const west = grid.firstColumn * grid.step
  const east = (grid.firstColumn + grid.columns - 1) * grid.step
  return [[west, north], [east, north], [east, south], [west, south]] as [
    [number, number], [number, number], [number, number], [number, number],
  ]
}

/** One score per point. An hour like 5.5 is halfway between hours 5 and 6. */
export function scoresAt(data: HeatmapData, condition: Condition, hour: number) {
  const before = Math.floor(hour)
  const after = Math.min(before + 1, 48)
  const part = hour - before
  const names = condition === 'all' ? (['wind', 'rain', 'snow'] as const) : [condition]
  return data.wind.map((_, point) =>
    Math.max(
      ...names.map((name) => {
        const hours = data[name][point]
        return hours[before] * (1 - part) + hours[after] * part
      }),
    ),
  )
}

/** Paint the scores as a smooth image. */
export function drawHeatmap(grid: Grid, scores: number[]) {
  const width = (grid.columns - 1) * PIXELS_PER_CELL
  const height = (grid.rows - 1) * PIXELS_PER_CELL
  const image = new ImageData(width, height)

  // Web maps stretch the north (Mercator), so rows are not evenly spaced.
  const top = mercator((grid.firstRow + grid.rows - 1) * grid.step)
  const bottom = mercator(grid.firstRow * grid.step)

  for (let y = 0; y < height; y++) {
    const lat = inverseMercator(top + ((bottom - top) * (y + 0.5)) / height)
    const row = lat / grid.step - grid.firstRow
    const row0 = Math.floor(row)
    const rowPart = row - row0

    for (let x = 0; x < width; x++) {
      const column = (x + 0.5) / PIXELS_PER_CELL
      const column0 = Math.floor(column)
      const columnPart = column - column0

      // Blend the four nearest points. A closer point counts more.
      let total = 0
      let weight = 0
      for (let corner = 0; corner < 4; corner++) {
        const up = corner >> 1
        const right = corner & 1
        const point = grid.cells[(row0 + up) * grid.columns + column0 + right]
        if (point < 0) continue
        const share = (up ? rowPart : 1 - rowPart) * (right ? columnPart : 1 - columnPart)
        total += scores[point] * share
        weight += share
      }
      if (weight === 0) continue

      const [red, green, blue, alpha] = COLORS[Math.round((total / weight) * 50)]
      const pixel = (y * width + x) * 4
      image.data[pixel] = red
      image.data[pixel + 1] = green
      image.data[pixel + 2] = blue
      image.data[pixel + 3] = alpha * weight // fades out at the edge
    }
  }
  return image
}

/** Blend between the level colours. Each level has its pure colour in its middle. */
function colorFor(score: number) {
  const position = Math.min(Math.max(score - 0.5, 0), 4)
  const level = Math.min(Math.floor(position), 3)
  const part = position - level
  const from = hexToRgb(LEVELS[level].color)
  const to = hexToRgb(LEVELS[level + 1].color)
  const rgb = from.map((value, index) => value + (to[index] - value) * part)
  // Bad weather is more solid, so it stands out.
  const alpha = 90 + 110 * Math.min(score / 3, 1)
  return [...rgb, alpha]
}

function hexToRgb(hex: string) {
  return [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16))
}

function mercator(lat: number) {
  return Math.asinh(Math.tan((lat * Math.PI) / 180))
}

function inverseMercator(y: number) {
  return (Math.atan(Math.sinh(y)) * 180) / Math.PI
}