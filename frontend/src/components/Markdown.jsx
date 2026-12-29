import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// Images are dropped: a model's reply shouldn't make the browser contact other sites.
const components = {
  table: ({ children }) => <div className="table"><table>{children}</table></div>,
  img: ({ alt }) => <em>{alt}</em>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noreferrer">{children}</a>
  ),
}

export default function Markdown({ children }) {
  return (
    <div className="markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>{children}</ReactMarkdown>
    </div>
  )
}
