export default function History({ conversations, currentId, onOpen, onDelete }) {
  return (
    <nav className="history" aria-label="Past conversations">
      {conversations.length === 0 && <p className="muted">Your past questions will appear here.</p>}
      {conversations.map((c) => (
        <div key={c.id} className={c.id === currentId ? 'row active' : 'row'}>
          <button className="open" onClick={() => onOpen(c.id)} title={c.title}>{c.title}</button>
          <button className="delete" onClick={() => onDelete(c.id)} aria-label={`Delete ${c.title}`}>
            ×
          </button>
        </div>
      ))}
    </nav>
  )
}
