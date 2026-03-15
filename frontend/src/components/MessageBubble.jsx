import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export default function MessageBubble({ msg }) {
  return (
    <div className={`bubble ${msg.role}${msg.isError ? ' error' : ''}${!msg.done ? ' streaming' : ''}`}>
      {msg.content ? (
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
      ) : (
        !msg.done && <span className="cursor-blink">▌</span>
      )}
    </div>
  )
}
