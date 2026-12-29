import { useCallback, useEffect, useRef, useState } from 'react'
import * as api from './api'
import Composer from './components/Composer'
import Council from './components/Council'
import History from './components/History'
import Turn from './components/Turn'

const pendingTurn = (question, models) => ({
  question,
  models,
  stage: 'answers',
  answers: {},
  labels: {},
  reviews: {},
  leaderboard: [],
  final: null,
  error: null,
})

const STORAGE_KEY = 'council-choices'
const NO_CHOICES = { off: [], chair: null, models: {} }

function loadChoices() {
  try {
    return { ...NO_CHOICES, ...JSON.parse(localStorage.getItem(STORAGE_KEY)) }
  } catch {
    return NO_CHOICES
  }
}

export default function App() {
  const [providers, setProviders] = useState(null)
  const [usage, setUsage] = useState(null)
  const [conversations, setConversations] = useState([])
  const [current, setCurrent] = useState(null)
  const [choices, setChoices] = useState(loadChoices)
  const [showHistory, setShowHistory] = useState(false)
  const [running, setRunning] = useState(null) // member ids while the council works
  const [error, setError] = useState(null)
  const controller = useRef(null)
  const thread = useRef(null)

  const refreshUsage = useCallback(() => api.getUsage().then(setUsage).catch(() => setUsage({})), [])
  const refreshProviders = useCallback(() => {
    refreshUsage()
    return api.listProviders().then(setProviders).catch((e) => setError(e.message))
  }, [refreshUsage])
  const refreshConversations = useCallback(
    () => api.listConversations().then(setConversations).catch((e) => setError(e.message)),
    [],
  )

  useEffect(() => {
    refreshProviders()
    refreshConversations()
  }, [refreshProviders, refreshConversations])

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(choices)), [choices])

  const members = (providers ?? [])
    .filter((p) => p.ready && !choices.off.includes(p.id))
    .map((p) => p.id)
  const chair = members.includes(choices.chair) ? choices.chair : members[0]
  // Ignore a remembered model that the provider no longer offers
  const models = Object.fromEntries(
    (providers ?? [])
      .filter((p) => p.models?.some((m) => m.id === choices.models[p.id]))
      .map((p) => [p.id, choices.models[p.id]]),
  )
  const choose = (change) => setChoices((c) => ({ ...c, ...change }))

  const guard = (action) => async (...args) => {
    setError(null)
    try {
      await action(...args)
    } catch (e) {
      setError(e.message)
    }
  }

  const open = guard(async (id) => {
    setCurrent(await api.getConversation(id))
    setShowHistory(false)
  })

  const remove = guard(async (id) => {
    if (!window.confirm('Delete this conversation?')) return
    await api.deleteConversation(id)
    if (current?.id === id) setCurrent(null)
    await refreshConversations()
  })

  const send = async (question) => {
    setError(null)
    setShowHistory(false)
    setRunning(members)
    controller.current = new AbortController()
    const used = Object.fromEntries(Object.entries(models).filter(([id]) => members.includes(id)))
    let conversation = current
    try {
      conversation ??= await api.createConversation()
      const turns = conversation.turns
      const show = (turn) => setCurrent({ ...conversation, turns: [...turns, turn] })
      show(pendingTurn(question, used))
      setTimeout(() => thread.current?.lastElementChild?.scrollIntoView({ behavior: 'smooth' }), 50)
      await api.ask(
        conversation.id,
        { question, members, chair, models: used },
        show,
        controller.current.signal,
      )
    } catch (e) {
      const stopped = e.name === 'AbortError'
      if (!stopped) setError(e.message)
      setCurrent((c) =>
        c && {
          ...c,
          turns: c.turns.map((t, i) =>
            i === c.turns.length - 1 ? { ...t, stage: stopped ? 'stopped' : 'failed' } : t,
          ),
        },
      )
    } finally {
      setRunning(null)
      refreshConversations()
      refreshUsage()
    }
  }

  const lastTurn = current?.turns.at(-1)

  return (
    <div className="app">
      <main>
        <header>
          <strong>Council</strong>
          <button
            aria-expanded={showHistory}
            disabled={running !== null}
            onClick={() => setShowHistory((s) => !s)}
          >
            History
          </button>
          <button
            disabled={running !== null}
            onClick={() => {
              setCurrent(null)
              setShowHistory(false)
            }}
          >
            New question
          </button>
        </header>
        {showHistory && (
          <History
            conversations={conversations}
            currentId={current?.id}
            onOpen={open}
            onDelete={remove}
          />
        )}
        <div className="thread" ref={thread}>
          {!current?.turns.length && (
            <div className="empty">
              <h1>What do you want to know?</h1>
              <p>
                Each model answers on its own, then reviews the others without knowing who wrote
                what. The chair turns it all into one answer.
              </p>
            </div>
          )}
          {current?.turns.map((turn, i) => (
            <Turn
              key={`${current.id}-${i}`}
              turn={turn}
              providers={providers ?? []}
              running={i === current.turns.length - 1 ? (running ?? []) : []}
            />
          ))}
        </div>
        <div className="bottom">
          {error && <p className="error" role="alert">{error}</p>}
          <Composer
            canSend={members.length > 0}
            running={running !== null}
            onSend={send}
            onStop={() => controller.current?.abort()}
          />
        </div>
      </main>
      <Council
        providers={providers}
        members={members}
        chair={chair}
        models={models}
        usage={usage}
        turn={lastTurn}
        running={running}
        onToggle={(id) =>
          choose({
            off: choices.off.includes(id)
              ? choices.off.filter((x) => x !== id)
              : [...choices.off, id],
          })
        }
        onChair={(id) => choose({ chair: id })}
        onModel={(id, model) => choose({ models: { ...choices.models, [id]: model } })}
        onRefresh={refreshProviders}
      />
    </div>
  )
}
