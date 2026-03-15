/**
 * FlowTrace — real-time execution graph visualizer.
 *
 * Shows the 3 LangGraph nodes (classify → invoke → synthesize)
 * with the 8 specialist agents fanning out from the invoke node.
 * Animates status in lockstep with SSE events.
 */
import GraphNode from './GraphNode.jsx'

const AGENTS = [
  { key: 'search_agent',         label: 'Search',       emoji: '🔍' },
  { key: 'catalog_agent',        label: 'Catalog',      emoji: '📦' },
  { key: 'recommendation_agent', label: 'Recommend',    emoji: '⭐' },
  { key: 'order_agent',          label: 'Orders',       emoji: '📋' },
  { key: 'support_agent',        label: 'Support',      emoji: '🎧' },
  { key: 'pricing_agent',        label: 'Pricing',      emoji: '💰' },
  { key: 'fraud_agent',          label: 'Fraud',        emoji: '🛡️' },
  { key: 'analytics_agent',      label: 'Analytics',    emoji: '📊' },
]

export default function FlowTrace({ execution }) {
  const e = execution
  const anyDone = e.synthesize === 'done'

  return (
    <div className="flow-panel">
      <div className="flow-header">
        <span className="flow-title">⚡ Execution Trace</span>
        {e.latencyMs != null && (
          <span className="flow-latency">{e.latencyMs.toFixed(0)} ms</span>
        )}
      </div>

      <div className="flow-canvas">
        {/* ── START ── */}
        <div className="flow-level">
          <GraphNode
            label="START"
            emoji="▶"
            status={e.classify_intent !== 'idle' ? 'done' : 'idle'}
            variant="start"
          />
        </div>

        <Edge status={e.classify_intent !== 'idle' ? 'active' : 'idle'} />

        {/* ── Classify Intent ── */}
        <div className="flow-level">
          <GraphNode
            label="Classify Intent"
            emoji="🧠"
            status={e.classify_intent}
            subtitle="Orchestrator · claude-sonnet"
            detail={e.intent ? `plan: ${e.intent}` : ''}
            variant="orchestrator"
          />
        </div>

        <Edge status={e.invoke_agents !== 'idle' ? 'active' : 'idle'} />

        {/* ── Invoke Agents ── */}
        <div className="flow-level">
          <GraphNode
            label="Invoke Agents"
            emoji="⚡"
            status={e.invoke_agents}
            subtitle={`${e.activeAgents.length || '—'} agent(s) in parallel`}
            variant="orchestrator"
          />
        </div>

        {/* ── Fan-out to agents ── */}
        <div className="flow-fanout">
          <div className="fanout-lines">
            {AGENTS.map(a => (
              <div
                key={a.key}
                className={`fanout-line ${e.agents[a.key] !== 'idle' && e.agents[a.key] !== 'skipped' ? 'active' : ''}`}
              />
            ))}
          </div>
          <div className="flow-agents">
            {AGENTS.map(a => (
              <GraphNode
                key={a.key}
                label={a.label}
                emoji={a.emoji}
                status={e.agents[a.key]}
                variant="agent"
                small
              />
            ))}
          </div>
        </div>

        <Edge status={e.synthesize !== 'idle' ? 'active' : 'idle'} />

        {/* ── Synthesize ── */}
        <div className="flow-level">
          <GraphNode
            label="Synthesize"
            emoji="✍️"
            status={e.synthesize}
            subtitle="Merge agent responses"
            variant="orchestrator"
          />
        </div>

        <Edge status={anyDone ? 'active' : 'idle'} />

        {/* ── END ── */}
        <div className="flow-level">
          <GraphNode
            label="END"
            emoji="🏁"
            status={anyDone ? 'done' : 'idle'}
            variant="end"
          />
        </div>
      </div>

      {/* ── Legend ── */}
      <div className="flow-legend">
        <LegendDot color="var(--n-idle)"    label="Idle" />
        <LegendDot color="var(--n-running)" label="Running" />
        <LegendDot color="var(--n-done)"    label="Done" />
        <LegendDot color="var(--n-skipped)" label="Skipped" />
        <LegendDot color="var(--n-error)"   label="Error" />
      </div>
    </div>
  )
}

function Edge({ status }) {
  return (
    <div className={`flow-edge ${status}`}>
      <div className="edge-line" />
      <div className="edge-arrow">▼</div>
    </div>
  )
}

function LegendDot({ color, label }) {
  return (
    <span className="legend-item">
      <span className="legend-dot" style={{ background: color }} />
      {label}
    </span>
  )
}
