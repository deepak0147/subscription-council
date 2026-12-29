import { duration, speedRanking } from '../time'
import Markdown from './Markdown'
import Timer from './Timer'

const PROGRESS = {
  answers: 'Step 1 of 3: collecting answers',
  reviews: 'Step 2 of 3: reviewing each other anonymously',
  final: 'Step 3 of 3: the chair is writing the final answer',
}

/** One expandable row per member. Used for both answers and reviews. */
function Rows({ title, ids, entries, name, note, render }) {
  return (
    <section className="rows">
      <h2>{title}</h2>
      {ids.map((id) => {
        const entry = entries[id]
        return (
          <details key={id}>
            <summary>
              <span className="name">{name(id)}</span>
              <span className="note">{entry?.error ? 'Failed' : entry ? note?.(id) : 'Working…'}</span>
              <span className="time">
                {entry ? entry.seconds != null && duration(entry.seconds) : <Timer />}
              </span>
            </summary>
            <div className="body">
              {entry?.error && <p className="error">{entry.error}</p>}
              {entry?.text && render(entry)}
              {!entry && <p className="muted">Nothing to show yet.</p>}
            </div>
          </details>
        )
      })}
    </section>
  )
}

export default function Turn({ turn, providers, running }) {
  const name = (id) => providers.find((p) => p.id === id)?.name ?? id
  const modelName = (id) => {
    const model = turn.models?.[id]
    return providers.find((p) => p.id === id)?.models?.find((m) => m.id === model)?.name ?? model
  }
  const progress = PROGRESS[turn.stage]
  const speed = speedRanking(turn)
  const byTime = (a, b) => (turn.answers[a]?.seconds ?? Infinity) - (turn.answers[b]?.seconds ?? Infinity)
  const answerIds = [
    ...new Set([...Object.keys(turn.answers).sort(byTime), ...(turn.stage === 'answers' ? running : [])]),
  ]
  const reviewIds = (
    turn.stage === 'reviews' ? Object.values(turn.labels) : Object.keys(turn.reviews)
  ).toSorted()

  const speedNote = (id) => {
    const rank = speed[id]
    const text = rank && (rank.first ? 'Fastest' : `${rank.place}, ${duration(rank.behind)} slower`)
    return [modelName(id), text].filter(Boolean).join(' · ')
  }

  const averages = turn.leaderboard.map((row) => row.average_rank)
  const tied = averages.length > 1 && new Set(averages).size === 1

  // Reviewers saw only "Response A"; put real names back for the reader
  const reveal = (text) =>
    text.replace(/Response ([A-Z])\b/g, (label) =>
      turn.labels[label] ? `**${name(turn.labels[label])}**` : label,
    )

  return (
    <article>
      <p className="question">{turn.question}</p>
      {progress && (
        <p className="progress"><span className="pulse" />{progress}<span className="time"><Timer key={turn.stage} /></span></p>
      )}
      {turn.stage === 'stopped' && <p className="muted">Stopped before the final answer.</p>}
      {turn.error && <p className="error">{turn.error}</p>}

      {turn.final && (
        <section className="final">
          <Markdown>{turn.final.text}</Markdown>
          <p className="muted">
            Final answer by {name(turn.final.provider)}
            {turn.final.seconds != null && `, written in ${duration(turn.final.seconds)}`}
            {turn.seconds > 0 && `. Whole council: ${duration(turn.seconds)}`}
          </p>
        </section>
      )}

      {answerIds.length > 0 && (
        <Rows
          title="What each model said"
          ids={answerIds}
          entries={turn.answers}
          name={name}
          note={speedNote}
          render={(e) => <Markdown>{e.text}</Markdown>}
        />
      )}

      {turn.leaderboard.length > 0 && turn.stage !== 'reviews' && (
        <section>
          <h2>How they rated each other</h2>
          {tied && <p className="muted">It's a tie: the votes don't favour any answer.</p>}
          <ol className="board">
            {turn.leaderboard.map((row) => (
              <li key={row.provider} value={averages.indexOf(row.average_rank) + 1}>
                {name(row.provider)}
                <span className="muted">
                  average place {row.average_rank} from {row.votes} {row.votes === 1 ? 'vote' : 'votes'}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {reviewIds.length > 0 && (
        <Rows
          title="Reviews"
          ids={reviewIds}
          entries={turn.reviews}
          name={name}
          render={(e) => (
            <>
              <p className="muted">
                Written without knowing the authors. Names were added afterwards.
                {e.ranking.length === 0 && ' No valid ranking was found, so this review has no vote.'}
              </p>
              <Markdown>{reveal(e.text)}</Markdown>
            </>
          )}
        />
      )}
    </article>
  )
}
