import { useState, useRef, useEffect, useCallback } from 'react'
import MessageBubble from './MessageBubble.jsx'
import AgentBadge from './AgentBadge.jsx'
import SourcesList from './SourcesList.jsx'
import { parseSSEStream } from '../utils/sse.js'

const SUGGESTED = [
  'Show me outdoor gear under $200',
  "What's the status of my order #8892?",
  'Do you have any headphones on sale?',
  'Can I return my MacBook Pro?',
  'Apply coupon SAVE20 to NutriBullet',
]

let _sessionId = `sess-${Math.random().toString(36).slice(2, 10)}`

export default function Chat({ onExecutionEvent }) {
  const fireExec = (ev, data) => onExecutionEvent?.(ev, data)
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      content: "Hi! I'm your ecommerce AI assistant. Ask me about products, orders, pricing, or recommendations.",
      agents: [],
      sources: [],
      done: true,
    },
  ])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [userId, setUserId] = useState('u_12345')
  const [showSettings, setShowSettings] = useState(false)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)
  const abortRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = useCallback(
    async (text) => {
      const query = (text ?? input).trim()
      if (!query || streaming) return

      setInput('')
      setStreaming(true)
      fireExec('__reset', null)

      // Add user message
      const userMsg = { id: `u-${Date.now()}`, role: 'user', content: query, done: true }
      // Add empty assistant placeholder
      const assistantId = `a-${Date.now()}`
      const assistantMsg = {
        id: assistantId,
        role: 'assistant',
        content: '',
        agents: [],
        sources: [],
        done: false,
      }

      setMessages((prev) => [...prev, userMsg, assistantMsg])

      const controller = new AbortController()
      abortRef.current = controller

      try {
        const resp = await fetch('/v1/chat/stream', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            message: query,
            session_id: _sessionId,
            user_id: userId || undefined,
          }),
          signal: controller.signal,
        })

        if (!resp.ok) {
          throw new Error(`HTTP ${resp.status}`)
        }

        await parseSSEStream(resp.body, (event, data) => {
          // forward every SSE event to the flow trace
          fireExec(event, data)

          setMessages((prev) => {
            const msgs = [...prev]
            const idx = msgs.findIndex((m) => m.id === assistantId)
            if (idx === -1) return msgs
            const msg = { ...msgs[idx] }

            if (event === 'classify_done' || event === 'agent_routing') {
              msg.agents = data.agents ?? msg.agents ?? []
            } else if (event === 'token') {
              msg.content += data.text ?? ''
            } else if (event === 'sources') {
              // backend sends {chunks:[...]} or a raw array
              const raw = Array.isArray(data) ? data : (data?.chunks ?? [])
              msg.sources = raw
            } else if (event === 'done') {
              msg.done = true
              if (data.session_id) _sessionId = data.session_id
            } else if (event === 'error') {
              msg.content = `⚠️ ${data.message ?? data.error ?? 'Something went wrong.'}`
              msg.done = true
              msg.isError = true
            }

            msgs[idx] = msg
            return msgs
          })
        })
      } catch (err) {
        if (err.name !== 'AbortError') {
          setMessages((prev) => {
            const msgs = [...prev]
            const idx = msgs.findIndex((m) => m.id === assistantId)
            if (idx !== -1) {
              msgs[idx] = {
                ...msgs[idx],
                content: `⚠️ Connection error: ${err.message}`,
                done: true,
                isError: true,
              }
            }
            return msgs
          })
        }
      } finally {
        setStreaming(false)
        abortRef.current = null
        inputRef.current?.focus()
      }
    },
    [input, streaming, userId, onExecutionEvent],
  )

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  const stopStream = () => {
    abortRef.current?.abort()
  }

  const clearChat = () => {
    _sessionId = `sess-${Math.random().toString(36).slice(2, 10)}`
    setMessages([
      {
        id: 'welcome',
        role: 'assistant',
        content: "Chat cleared. How can I help you?",
        agents: [],
        sources: [],
        done: true,
      },
    ])
  }

  return (
    <div className="chat-shell">
      {/* ── Header ── */}
      <header className="chat-header">
        <div className="header-left">
          <span className="logo">🛒</span>
          <div>
            <div className="header-title">AgenticRAG Chat</div>
            <div className="header-sub">8-agent AI · LangGraph · Claude</div>
          </div>
        </div>
        <div className="header-actions">
          <button className="icon-btn" title="Settings" onClick={() => setShowSettings((v) => !v)}>⚙️</button>
          <button className="icon-btn" title="New chat" onClick={clearChat}>🗑️</button>
        </div>
      </header>

      {/* ── Settings panel ── */}
      {showSettings && (
        <div className="settings-panel">
          <label>
            User ID
            <input
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              placeholder="anonymous"
            />
          </label>
          <label>
            Session ID
            <input value={_sessionId} readOnly />
          </label>
        </div>
      )}

      {/* ── Messages ── */}
      <main className="chat-body">
        {messages.map((msg) => (
          <div key={msg.id} className={`msg-row ${msg.role}`}>
            <div className="avatar">{msg.role === 'user' ? '🧑' : '🤖'}</div>
            <div className="bubble-col">
              {msg.agents?.length > 0 && (
                <div className="agent-row">
                  {msg.agents.map((a) => <AgentBadge key={a} name={a} />)}
                </div>
              )}
              <MessageBubble msg={msg} />
              {msg.sources?.length > 0 && msg.done && (
                <SourcesList sources={msg.sources} />
              )}
            </div>
          </div>
        ))}

        {/* Typing indicator */}
        {streaming && (
          <div className="msg-row assistant typing-indicator-row">
            <div className="avatar">🤖</div>
            <div className="bubble-col">
              <div className="bubble assistant">
                <span className="dot" /><span className="dot" /><span className="dot" />
              </div>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </main>

      {/* ── Suggestions (only when first/welcome) ── */}
      {messages.length === 1 && (
        <div className="suggestions">
          {SUGGESTED.map((s) => (
            <button key={s} className="suggestion-chip" onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      {/* ── Input ── */}
      <footer className="chat-footer">
        <textarea
          ref={inputRef}
          className="chat-input"
          rows={1}
          placeholder="Ask about products, orders, pricing…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={streaming}
        />
        {streaming ? (
          <button className="send-btn stop" onClick={stopStream} title="Stop">■</button>
        ) : (
          <button className="send-btn" onClick={() => send()} disabled={!input.trim()} title="Send">
            ➤
          </button>
        )}
      </footer>
    </div>
  )
}
