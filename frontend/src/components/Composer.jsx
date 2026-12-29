import { useState } from 'react'

export default function Composer({ canSend, running, onSend, onStop }) {
  const [text, setText] = useState('')
  const allowed = canSend && !running && text.trim() !== ''

  const submit = (event) => {
    event.preventDefault()
    if (!allowed) return
    onSend(text.trim())
    setText('')
  }

  return (
    <form className="composer" onSubmit={submit}>
      <textarea
        aria-label="Your question"
        placeholder={canSend ? 'Ask the council…' : 'Connect at least one model to start'}
        rows={1}
        maxLength={20000}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e)
        }}
      />
      {running ? (
        <button type="button" onClick={onStop}>Stop</button>
      ) : (
        <button className="primary" disabled={!allowed}>Ask council</button>
      )}
    </form>
  )
}
