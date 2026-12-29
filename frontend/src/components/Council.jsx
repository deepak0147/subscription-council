import { duration, speedRanking } from '../time'
import Timer from './Timer'

function Usage({ limits }) {
  if (!limits) return <p className="muted">Checking usage…</p>
  if (limits.length === 0) return <p className="muted">Usage isn't available right now.</p>
  return limits.map((l) => (
    <div key={l.label} className="limit" title={`Resets ${l.resets}`}>
      <span>{l.label}</span>
      <strong>{l.used_percent}% used</strong>
      <meter min="0" max="100" high="80" value={l.used_percent} aria-label={l.label} />
      <span className="resets">Resets {l.resets}</span>
    </div>
  ))
}

function Speed({ rank, answer, waiting }) {
  if (waiting) return 'Answering…'
  if (answer?.error) return 'Failed'
  if (!rank) return 'No response yet'
  if (rank.first) return <span className="fastest">Fastest</span>
  return `${rank.place}, ${duration(rank.behind)} slower`
}

/** The side panel: who takes part, which model, how fast, and how much plan is left. */
export default function Council({
  providers, members, chair, models, usage, turn, running,
  onToggle, onChair, onModel, onRefresh,
}) {
  const ranks = speedRanking(turn)
  const slowest = Math.max(...Object.values(turn?.answers ?? {}).map((a) => a.seconds ?? 0), 1)
  const missing = (providers ?? []).filter((p) => !p.ready)

  return (
    <aside>
      <h2>Your council</h2>
      {!providers && <p className="muted">Checking who is signed in…</p>}
      {providers?.map((p) => {
        const answer = turn?.answers[p.id]
        const waiting = !answer && turn?.stage === 'answers' && running?.includes(p.id)
        return (
          <section key={p.id} className={members.includes(p.id) ? 'member' : 'member off'}>
            <div className="who">
              <label>
                <input
                  type="checkbox"
                  checked={members.includes(p.id)}
                  disabled={!p.ready || running !== null}
                  onChange={() => onToggle(p.id)}
                />
                {p.name}
              </label>
              {p.models?.length > 0 && (
                <select
                  aria-label={`${p.name} model`}
                  value={models[p.id] ?? ''}
                  disabled={running !== null}
                  onChange={(e) => onModel(p.id, e.target.value)}
                >
                  <option value="">Default model</option>
                  {p.models.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                </select>
              )}
            </div>
            <div className="speed">
              <span className="big">
                {waiting ? <Timer /> : answer?.seconds != null ? duration(answer.seconds) : '–'}
              </span>
              <span className="muted"><Speed rank={ranks[p.id]} answer={answer} waiting={waiting} /></span>
            </div>
            <div className="track">
              <div
                className={ranks[p.id]?.first ? 'fill first' : 'fill'}
                style={{ width: `${((answer?.seconds ?? 0) / slowest) * 100}%` }}
              />
            </div>
            {p.ready && <Usage limits={usage?.[p.id]} />}
          </section>
        )
      })}

      {members.length > 0 && (
        <label className="chair">
          <span>
            Chair
            <span className="muted">Writes the final answer</span>
          </span>
          <select value={chair} disabled={running !== null} onChange={(e) => onChair(e.target.value)}>
            {members.map((id) => (
              <option key={id} value={id}>{providers.find((p) => p.id === id).name}</option>
            ))}
          </select>
        </label>
      )}

      {missing.length > 0 && (
        <details className="setup" open={members.length === 0}>
          <summary>Connect {missing.map((p) => p.name).join(', ')}</summary>
          <p className="muted">Run these in your terminal, then check again.</p>
          {missing.map((p) => (
            <code key={p.id}>
              {p.installed ? p.login_command : `${p.install_command}\n${p.login_command}`}
            </code>
          ))}
          <button onClick={onRefresh}>Check again</button>
        </details>
      )}
    </aside>
  )
}
