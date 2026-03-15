import { useState, useCallback } from 'react'
import Chat from './components/Chat.jsx'
import FlowTrace from './components/FlowTrace.jsx'
import ReactFlowGraph from './components/ReactFlowGraph.jsx'
import MermaidGraph from './components/MermaidGraph.jsx'

const AGENT_NAMES = [
  'search_agent','catalog_agent','recommendation_agent','order_agent',
  'support_agent','pricing_agent','fraud_agent','analytics_agent',
]

/* Normalise agent name: ensure it ends with _agent */
function agentKey(name) {
  return name?.includes('_agent') ? name : (name + '_agent')
}

/* Initial per-agent sub-step record */
function makeSubSteps() {
  const s = {}
  AGENT_NAMES.forEach(a => {
    s[a] = { planning: 'idle', rag: 'idle', ragChunks: 0, llm: 'idle' }
  })
  return s
}

/* Build full initial execution state */
function makeInitialExec() {
  const agents = {}
  AGENT_NAMES.forEach(a => { agents[a] = 'idle' })
  return {
    classify_intent: 'idle',
    invoke_agents:   'idle',
    synthesize:      'idle',
    agents,
    agentSubSteps:   makeSubSteps(),
    activeAgents:    [],
    intent:          '',
    routingPlan:     '',
    latencyMs:       null,
  }
}

/* Step-log entry factory */
const LOG_META = {
  start:          { icon: '🚀', label: 'Pipeline started',       color: '#6366f1' },
  classify_start: { icon: '🎯', label: 'Classifying intent…',    color: '#7c3aed' },
  classify_done:  { icon: '✅', label: 'Intent classified',       color: '#7c3aed' },
  agent_start:    { icon: '▶',  label: (d) => `${agentKey(d.agent)} started`,  color: '#0369a1' },
  planning_start: { icon: '🗺', label: (d) => `${agentKey(d.agent)}: planning`, color: '#0284c7' },
  planning_done:  { icon: '✓',  label: (d) => `${agentKey(d.agent)}: plan done`, color: '#0284c7' },
  rag_start:      { icon: '🔍', label: (d) => `${agentKey(d.agent)}: fetching docs`, color: '#06b6d4' },
  rag_done:       { icon: '📄', label: (d) => `${agentKey(d.agent)}: ${d.chunks ?? 0} chunks`, color: '#06b6d4' },
  llm_start:      { icon: '🧠', label: (d) => `${agentKey(d.agent)}: LLM call`,   color: '#f59e0b' },
  llm_done:       { icon: '💡', label: (d) => `${agentKey(d.agent)}: LLM done`,   color: '#f59e0b' },
  agent_done:     { icon: d => d.status === 'success' ? '✅' : '❌',
                    label: (d) => `${agentKey(d.agent)} ${d.status ?? 'done'}`,  color: '#0369a1' },
  synthesize_start:{ icon: '🔗', label: 'Synthesizing answer…',  color: '#7e22ce' },
  synthesize_done: { icon: '✅', label: 'Synthesis done',          color: '#7e22ce' },
  done:           { icon: '🏁', label: (d) => `Done · ${d.latency_ms?.toFixed(0) ?? '?'}ms`, color: '#22c55e' },
  error:          { icon: '❌', label: 'Error',                   color: '#ef4444' },
}

function makeLogEntry(event, data) {
  const meta = LOG_META[event]
  if (!meta) return null
  const icon  = typeof meta.icon  === 'function' ? meta.icon(data)  : meta.icon
  const label = typeof meta.label === 'function' ? meta.label(data) : meta.label
  return { ts: Date.now(), event, icon, label, color: meta.color, data }
}

export default function App() {
  const [execution, setExecution] = useState(makeInitialExec())
  const [stepLog,   setStepLog]   = useState([])
  // view: 'chat' | 'reactflow' | 'mermaid' | 'classic'
  const [view, setView] = useState('reactflow')

  const handleExecEvent = useCallback((event, data) => {
    // Append to step log
    const entry = makeLogEntry(event, data)
    if (entry) {
      setStepLog(prev => event === '__reset' ? [] : [...prev, entry])
    }
    if (event === '__reset') {
      setStepLog([])
    }

    setExecution(prev => {
      const next = {
        ...prev,
        agents:        { ...prev.agents },
        agentSubSteps: { ...prev.agentSubSteps },
      }
      // Deep-copy the sub-steps for the relevant agent (if any)
      const aKey = data?.agent ? agentKey(data.agent) : null
      if (aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey] = { ...next.agentSubSteps[aKey] }
      }

      if (event === '__reset') return makeInitialExec()

      // ── Pipeline stages ──────────────────────────────────────────

      if (event === 'start') {
        next.classify_intent = 'idle'
        next.invoke_agents   = 'idle'
        next.synthesize      = 'idle'
        next.activeAgents    = []
        next.latencyMs       = null
        next.intent          = ''
        next.routingPlan     = ''
        AGENT_NAMES.forEach(a => {
          next.agents[a] = 'idle'
          next.agentSubSteps[a] = { planning: 'idle', rag: 'idle', ragChunks: 0, llm: 'idle' }
        })
      }

      if (event === 'classify_start') {
        next.classify_intent = 'running'
      }

      if (event === 'classify_done') {
        next.classify_intent = 'done'
        const intents = data.intents ?? []
        next.intent = intents.length
          ? intents.map(i => `${i.intent} (${(i.confidence ?? 0).toFixed(2)}) → ${i.agent}`).join(' | ')
          : data.routing_plan ?? ''
        next.routingPlan = data.routing_plan ?? 'sequential'
        const selected = (data.agents ?? []).map(n => agentKey(n))
        next.activeAgents = [...new Set([...selected, 'fraud_agent'])]
        AGENT_NAMES.forEach(a => {
          if (!next.activeAgents.includes(a)) next.agents[a] = 'skipped'
        })
      }

      if (event === 'agent_routing') {
        next.invoke_agents = 'running'
      }

      if (event === 'agent_start') {
        next.agents[aKey]  = 'running'
        next.invoke_agents = 'running'
      }

      // ── Sub-step events ──────────────────────────────────────────

      if (event === 'planning_start' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].planning = 'running'
      }
      if (event === 'planning_done' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].planning = 'done'
      }
      if (event === 'rag_start' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].rag = 'running'
      }
      if (event === 'rag_done' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].rag      = 'done'
        next.agentSubSteps[aKey].ragChunks = data.chunks ?? 0
      }
      if (event === 'llm_start' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].llm = 'running'
      }
      if (event === 'llm_done' && aKey && next.agentSubSteps[aKey]) {
        next.agentSubSteps[aKey].llm = 'done'
      }

      // ── Agent done ───────────────────────────────────────────────

      if (event === 'agent_done') {
        next.agents[aKey] = data.status === 'success' ? 'done'
                          : data.status === 'failed'  ? 'error' : 'done'
        // Mark any sub-steps still running as done
        if (next.agentSubSteps[aKey]) {
          const ss = next.agentSubSteps[aKey]
          if (ss.planning === 'running') ss.planning = 'done'
          if (ss.rag      === 'running') ss.rag      = 'done'
          if (ss.llm      === 'running') ss.llm      = 'done'
        }
        const allDone = next.activeAgents.every(
          a => next.agents[a] === 'done' || next.agents[a] === 'error'
        )
        if (allDone && next.activeAgents.length > 0) {
          next.invoke_agents = 'done'
        }
      }

      if (event === 'synthesize_start') {
        next.invoke_agents = 'done'
        next.synthesize    = 'running'
        AGENT_NAMES.forEach(a => {
          if (next.agents[a] === 'running') next.agents[a] = 'done'
        })
      }

      if (event === 'synthesize_done') {
        next.synthesize = 'done'
      }

      if (event === 'done') {
        next.synthesize = 'done'
        next.latencyMs  = data.latency_ms ?? null
      }

      if (event === 'error') {
        if (next.classify_intent === 'running') next.classify_intent = 'error'
        if (next.invoke_agents   === 'running') next.invoke_agents   = 'error'
        if (next.synthesize      === 'running') next.synthesize      = 'error'
        AGENT_NAMES.forEach(a => {
          if (next.agents[a] === 'running') next.agents[a] = 'error'
        })
      }

      return next
    })
  }, [])

  return (
    <div className="app-container">
      <div className="app-topbar">
        <span className="app-brand">🛒 AgenticRAG</span>
        <div className="app-tabs">
          <button className={`tab-btn${view === 'chat' ? ' active' : ''}`} onClick={() => setView('chat')}>
            💬 Chat
          </button>
          <button className={`tab-btn${view === 'reactflow' ? ' active' : ''}`} onClick={() => setView('reactflow')}>
            🔀 n8n Flow
          </button>
          <button className={`tab-btn${view === 'mermaid' ? ' active' : ''}`} onClick={() => setView('mermaid')}>
            📊 Mermaid
          </button>
          <button className={`tab-btn${view === 'classic' ? ' active' : ''}`} onClick={() => setView('classic')}>
            ⚡ Classic
          </button>
        </div>
        <span className="app-sub">LangGraph · Claude · 8 Agents</span>
      </div>
      <div className="app-body">
        {/* Chat is always rendered — side pane for graph views */}
        <div className={`pane pane-chat${view !== 'chat' ? ' pane-side' : ''}`}>
          <Chat onExecutionEvent={handleExecEvent} />
        </div>

        {view === 'reactflow' && (
          <div className="pane pane-flow pane-reactflow">
            <ReactFlowGraph execution={execution} stepLog={stepLog} />
          </div>
        )}

        {view === 'mermaid' && (
          <div className="pane pane-flow pane-mermaid-view">
            <MermaidGraph />
          </div>
        )}

        {view === 'classic' && (
          <div className="pane pane-flow">
            <FlowTrace execution={execution} />
          </div>
        )}
      </div>
    </div>
  )
}

