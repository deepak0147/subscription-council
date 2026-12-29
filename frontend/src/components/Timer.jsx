import { useEffect, useState } from 'react'
import { duration } from '../time'

/** Counts up from the moment it appears. */
export default function Timer() {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const start = Date.now()
    const id = setInterval(() => setSeconds((Date.now() - start) / 1000), 100)
    return () => clearInterval(id)
  }, [])
  return <>{duration(seconds)}</>
}
