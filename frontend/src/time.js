/** 3.62 -> "3.6s", 52.1 -> "52s", 132 -> "2m 12s" */
export const duration = (seconds) => {
  if (seconds < 9.95) return `${seconds.toFixed(1)}s`
  const s = Math.round(seconds)
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`
}

const PLACES = ['1st', '2nd', '3rd']

/**
 * Who responded first in a turn: { id: { place, behind, first } }.
 * Failed answers get no place.
 */
export function speedRanking(turn) {
  const finished = Object.entries(turn?.answers ?? {})
    .filter(([, a]) => a.text && a.seconds != null)
    .sort(([, a], [, b]) => a.seconds - b.seconds)
  return Object.fromEntries(
    finished.map(([id, a], i) => [
      id,
      {
        place: PLACES[i] ?? `${i + 1}th`,
        first: i === 0,
        behind: a.seconds - finished[0][1].seconds,
      },
    ]),
  )
}
