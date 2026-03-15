/**
 * n8n-style React Flow node components.
 *
 * Three types:
 *   n8nControl   — START / END pills
 *   n8nPipeline  — classify / invoke / synthesize (large card + colored header)
 *   n8nAgent     — specialist agents (card + inline planning/rag/llm sub-steps)
 *
 * All handles are on LEFT (target) / RIGHT (source) for LR layout.
 */
import { memo } from 'react'
import { Handle, Position } from '@xyflow/react'

/* ── Colour palette by node id / group ──────────────────────────── */
const HEADER_COLOR = {
  '__start__':          '#16a34a',  // green
  '__end__':            '#16a34a',
  'classify_intent':    '#7c3aed',  // violet  — Planning
  'invoke_agents':      '#1d4ed8',  // blue    — Routing / Dispatch
  'synthesize_response':'#7e22ce',  // purple  — Synthesis
  agent:                '#0369a1',  // sky     — all agents
}

function headerColor(nodeId, group) {
  return HEADER_COLOR[nodeId] ?? HEADER_COLOR[group] ?? '#374151'
}

/* ── Step status indicator ───────────────────────────────────────── */
const STEP_ICON = {
  idle:    <span className="n8n-step-dot n8n-step-idle"  />,
  running: <span className="n8n-step-dot n8n-step-running" />,
  done:    <span className="n8n-step-done">✓</span>,
  error:   <span className="n8n-step-err">✗</span>,
  skipped: <span className="n8n-step-dot n8n-step-skip"  />,
}

/* ── Big status badge on the node card ──────────────────────────── */
const CARD_BADGE = {
  idle:    null,
  running: <span className="n8n-badge n8n-badge-running">●&nbsp;Running</span>,
  done:    <span className="n8n-badge n8n-badge-done">✓&nbsp;Done</span>,
  skipped: <span className="n8n-badge n8n-badge-skip">○&nbsp;Skipped</span>,
  error:   <span className="n8n-badge n8n-badge-err">✗&nbsp;Error</span>,
}

/* ── Control Node (START / END) ──────────────────────────────────── */
export const N8nControlNode = memo(function N8nControlNode({ data }) {
  const status = data.status ?? 'idle'
  const color  = headerColor(data.nodeId, data.group)
  return (
    <div className={`n8n-ctrl n8n-status-${status}`} style={{ borderColor: color }}>
      <Handle type="target" position={Position.Left}  className="n8n-handle" />
      <span className="n8n-ctrl-emoji">{data.emoji}</span>
      <span className="n8n-ctrl-label">{data.label}</span>
      <Handle type="source" position={Position.Right} className="n8n-handle" />
    </div>
  )
})

/* ── Pipeline Node (classify / invoke / synthesize) ─────────────── */
export const N8nPipelineNode = memo(function N8nPipelineNode({ data }) {
  const status = data.status ?? 'idle'
  const color  = headerColor(data.nodeId, data.group)

  // Node-type descriptors
  const typeLabel = {
    classify_intent:     'PLANNING',
    invoke_agents:       'DISPATCH',
    synthesize_response: 'SYNTHESIS',
  }[data.nodeId] ?? 'PROCESS'

  return (
    <div className={`n8n-pipe n8n-status-${status}`}>
      <Handle type="target" position={Position.Left}  className="n8n-handle" />

      {/* Coloured header strip */}
      <div className="n8n-pipe-header" style={{ background: color }}>
        <span className="n8n-pipe-emoji">{data.emoji}</span>
        <div className="n8n-pipe-titles">
          <span className="n8n-pipe-type">{typeLabel}</span>
          <span className="n8n-pipe-name">{data.label}</span>
        </div>
        {CARD_BADGE[status]}
      </div>

      {/* Body — subtitle (intent / agent count) */}
      {data.subtitle && (
        <div className="n8n-pipe-body">
          <span className="n8n-pipe-sub">{data.subtitle}</span>
        </div>
      )}

      <Handle type="source" position={Position.Right} className="n8n-handle" />
    </div>
  )
})

/* ── Agent Node (specialist + sub-steps) ────────────────────────── */
export const N8nAgentNode = memo(function N8nAgentNode({ data }) {
  const status   = data.status   ?? 'idle'
  const planning = data.planning ?? 'idle'
  const rag      = data.rag      ?? 'idle'
  const llm      = data.llm      ?? 'idle'
  const chunks   = data.ragChunks ?? 0
  const color    = headerColor('agent', 'agent')

  return (
    <div className={`n8n-agent n8n-status-${status}`}>
      <Handle type="target" position={Position.Left}  className="n8n-handle" />

      {/* Header */}
      <div className="n8n-agent-header" style={{ background: color }}>
        <span className="n8n-agent-emoji">{data.emoji}</span>
        <span className="n8n-agent-name">{data.label}</span>
        {CARD_BADGE[status]}
      </div>

      {/* Sub-steps */}
      <div className="n8n-agent-steps">
        <div className={`n8n-step n8n-step-${planning}`}>
          {STEP_ICON[planning]}
          <span>Planning</span>
        </div>
        <div className={`n8n-step n8n-step-${rag}`}>
          {STEP_ICON[rag]}
          <span>RAG Retrieval{rag === 'done' ? ` (${chunks})` : ''}</span>
        </div>
        <div className={`n8n-step n8n-step-${llm}`}>
          {STEP_ICON[llm]}
          <span>LLM Reasoning</span>
        </div>
      </div>

      <Handle type="source" position={Position.Right} className="n8n-handle" />
    </div>
  )
})

/* ── Export node type map ────────────────────────────────────────── */
export const nodeTypes = {
  // n8n-style nodes (new)
  n8nControl:  N8nControlNode,
  n8nPipeline: N8nPipelineNode,
  n8nAgent:    N8nAgentNode,
  // legacy names kept for backward compat in case anything still references them
  controlNode:      N8nControlNode,
  orchestratorNode: N8nPipelineNode,
  agentNode:        N8nAgentNode,
}

