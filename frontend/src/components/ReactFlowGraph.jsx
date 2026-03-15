/**
 * ReactFlowGraph — n8n-style interactive execution flow visualizer.
 *
 * Shows the full pipeline (Planning → Dispatch → Agents → Synthesis) in a
 * horizontal left-to-right layout.  Each agent card displays three inline
 * sub-steps: Planning · RAG Retrieval · LLM Reasoning.
 *
 * A real-time Step Log panel on the right shows every SSE event as it arrives.
 */
import { useEffect, useMemo, useState, useRef } from 'react'
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import { nodeTypes } from './FlowNodes.jsx'
import useGraphTopology from '../hooks/useGraphTopology.js'
import { layoutGraph } from '../utils/layoutGraph.js'

/* ── MiniMap colour by execution status ──────────────────────────── */
function miniMapColor(node) {
  const s = node.data?.status
  if (s === 'running') return '#f59e0b'
  if (s === 'done')    return '#22c55e'
  if (s === 'error')   return '#ef4444'
  if (s === 'skipped') return '#475569'
  return '#6366f1'
}

/* ── Apply execution state → node / edge visuals ─────────────────── */
function applyExecution(rfNodes, rfEdges, execution) {
  const e = execution
  const statusMap = {
    '__start__':          e.classify_intent !== 'idle' ? 'done' : 'idle',
    'classify_intent':    e.classify_intent,
    'invoke_agents':      e.invoke_agents,
    'synthesize_response':e.synthesize,
    '__end__':            e.synthesize === 'done' ? 'done' : 'idle',
    ...e.agents,
  }

  const updatedNodes = rfNodes.map(n => {
    const status     = statusMap[n.id] ?? n.data.status ?? 'idle'
    let subtitle     = n.data.subtitle
    const subSteps   = e.agentSubSteps?.[n.id]   // e.g. { planning, rag, ragChunks, llm }

    if (n.id === 'invoke_agents') {
      const count = e.activeAgents.length
      subtitle = count ? `${count} agent(s) · ${e.routingPlan || 'sequential'}` : '—'
    } else if (n.id === 'classify_intent' && e.intent) {
      subtitle = e.intent
    }

    // Agent nodes: merge sub-step fields into data
    if (subSteps) {
      return {
        ...n,
        data: {
          ...n.data,
          status,
          subtitle,
          planning:  subSteps.planning,
          rag:       subSteps.rag,
          ragChunks: subSteps.ragChunks,
          llm:       subSteps.llm,
        },
      }
    }

    return { ...n, data: { ...n.data, status, subtitle } }
  })

  const updatedEdges = rfEdges.map(edge => {
    const srcStatus = statusMap[edge.source]
    const tgtStatus = statusMap[edge.target]
    const isActive  = srcStatus === 'done' || srcStatus === 'running'
    const isDone    = srcStatus === 'done' && (tgtStatus === 'done' || tgtStatus === 'running')
    return {
      ...edge,
      animated: isActive && !isDone,
      style: {
        ...edge.style,
        stroke: isDone   ? '#22c55e'
              : isActive ? '#f59e0b'
              :            (edge.style?.stroke ?? '#6366f1'),
        opacity:     isActive ? 1 : 0.35,
        strokeWidth: isActive ? 2 : 1,
      },
    }
  })

  return { updatedNodes, updatedEdges }
}

/* ── Step Log Panel ──────────────────────────────────────────────── */
function StepLog({ entries }) {
  const bottomRef = useRef(null)

  // Auto-scroll when new entries arrive
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [entries.length])

  return (
    <div className="n8n-steplog">
      <div className="n8n-steplog-header">
        <span>⚡ Execution Log</span>
        <span className="n8n-steplog-count">{entries.length}</span>
      </div>
      <div className="n8n-steplog-body">
        {entries.length === 0 && (
          <div className="n8n-steplog-empty">Send a message to see execution steps…</div>
        )}
        {entries.map((e, i) => (
          <div key={i} className="n8n-steplog-row">
            <span className="n8n-steplog-icon">{e.icon}</span>
            <div className="n8n-steplog-info">
              <span className="n8n-steplog-label">{e.label}</span>
              <span className="n8n-steplog-time">
                {new Date(e.ts).toLocaleTimeString([], { hour12: false, hour:'2-digit', minute:'2-digit', second:'2-digit', fractionalSecondDigits: 1 })}
              </span>
            </div>
            <span className="n8n-steplog-bar" style={{ background: e.color }} />
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}

/* ── Main component ──────────────────────────────────────────────── */
export default function ReactFlowGraph({ execution, stepLog = [] }) {
  const topology = useGraphTopology()
  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])
  const [layoutDone, setLayoutDone]      = useState(false)

  // Compute initial layout once topology arrives
  const baseLayout = useMemo(() => {
    if (topology.loading || topology.error || !topology.nodes.length) return null
    return layoutGraph(topology)
  }, [topology.loading, topology.error, topology.nodes.length])

  // Set initial nodes/edges
  useEffect(() => {
    if (!baseLayout) return
    setNodes(baseLayout.rfNodes)
    setEdges(baseLayout.rfEdges)
    setLayoutDone(true)
  }, [baseLayout])

  // React to execution updates → repaint nodes/edges
  useEffect(() => {
    if (!layoutDone || !baseLayout) return
    const { updatedNodes, updatedEdges } = applyExecution(
      baseLayout.rfNodes,
      baseLayout.rfEdges,
      execution,
    )
    setNodes(updatedNodes)
    setEdges(updatedEdges)
  }, [execution, layoutDone, baseLayout])

  if (topology.loading) {
    return (
      <div className="rf-loading">
        <div className="rf-spinner" />
        <p>Loading graph topology…</p>
      </div>
    )
  }

  if (topology.error) {
    return (
      <div className="rf-error">
        <p>⚠️ Failed to load graph: {topology.error}</p>
        <p className="rf-error-hint">Is the backend running on port 8000?</p>
      </div>
    )
  }

  return (
    <div className="n8n-wrapper">
      {/* Canvas */}
      <div className="n8n-canvas">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.15 }}
          minZoom={0.2}
          maxZoom={2.5}
          attributionPosition="bottom-left"
          proOptions={{ hideAttribution: true }}
        >
          <Background color="#1e293b" gap={24} size={1.2} variant="dots" />
          <Controls
            showInteractive={false}
            style={{ background: '#111827', borderColor: '#374151' }}
          />
          <MiniMap
            nodeColor={miniMapColor}
            maskColor="rgba(0,0,0,0.75)"
            style={{ background: '#0f172a', border: '1px solid #1e293b' }}
          />
        </ReactFlow>

        {/* Status legend + latency overlay */}
        <div className="n8n-legend">
          <LegendDot color="#6366f1" label="Idle"    />
          <LegendDot color="#f59e0b" label="Running" />
          <LegendDot color="#22c55e" label="Done"    />
          <LegendDot color="#475569" label="Skipped" />
          <LegendDot color="#ef4444" label="Error"   />
          {execution.latencyMs != null && (
            <span className="n8n-latency">⏱ {execution.latencyMs.toFixed(0)} ms total</span>
          )}
        </div>
      </div>

      {/* Step log sidebar */}
      <StepLog entries={stepLog} />
    </div>
  )
}

function LegendDot({ color, label }) {
  return (
    <span className="n8n-legend-item">
      <span className="n8n-legend-dot" style={{ background: color }} />
      {label}
    </span>
  )
}

