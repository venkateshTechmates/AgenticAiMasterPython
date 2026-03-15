import { useState } from 'react'

export default function SourcesList({ sources }) {
  const [open, setOpen] = useState(false)
  if (!sources?.length) return null

  return (
    <div className="sources">
      <button className="sources-toggle" onClick={() => setOpen((v) => !v)}>
        📎 {sources.length} source{sources.length !== 1 ? 's' : ''} {open ? '▲' : '▼'}
      </button>
      {open && (
        <ul className="sources-list">
          {sources.map((s, i) => (
            <li key={i}>
              <span className="source-num">[{i + 1}]</span>{' '}
              {s.url ? (
                <a href={s.url} target="_blank" rel="noreferrer">{s.title || s.url}</a>
              ) : (
                <span>{s.title || s.source || 'Source'}</span>
              )}
              {s.score != null && (
                <span className="source-score"> · {(s.score * 100).toFixed(0)}%</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
