/**
 * layoutGraph — dagre LR auto-layout for n8n-style horizontal workflow.
 *
 * Pipeline spine runs left → right:
 *   START → Planning → Routing → [agents fan-out] → Synthesis → END
 *
 * Each specialist agent sits in its own row between "invoke_agents" and
 * "synthesize_response", giving an n8n-like parallel-lanes appearance.
 */
import dagre from 'dagre'

// n8n-style node dimensions
const PIPE_W  = 220   // pipeline nodes (classify / invoke / synthesize)
const PIPE_H  = 88
const CTRL_W  = 72    // start / end pills
const CTRL_H  = 36
const AGENT_W = 200   // specialist agent cards
const AGENT_H = 110   // taller to show sub-steps (planning/rag/llm rows)

/**
 * Build React Flow nodes + edges from the backend topology + agent list.
 *
 * @param {{ nodes, edges, agents }} topology — from /v1/graph/topology
 * @returns {{ rfNodes: [], rfEdges: [] }}
 */
export function layoutGraph(topology) {
  const { nodes, edges, agents } = topology

  const g = new dagre.graphlib.Graph()
  g.setGraph({
    rankdir:  'LR',    // ← horizontal left-to-right (n8n style)
    ranksep:  90,      // horizontal gap between columns
    nodesep:  28,      // vertical gap between sibling nodes
    marginx:  40,
    marginy:  40,
  })
  g.setDefaultEdgeLabel(() => ({}))

  // ── Orchestrator spine nodes ──────────────────────────────────────
  for (const n of nodes) {
    const isCtrl = n.group === 'control'
    g.setNode(n.id, {
      width:  isCtrl ? CTRL_W : PIPE_W,
      height: isCtrl ? CTRL_H : PIPE_H,
    })
  }

  // ── Agent sub-nodes ───────────────────────────────────────────────
  const hasInvoke = nodes.some(n => n.id === 'invoke_agents')
  if (hasInvoke && agents.length) {
    for (const a of agents) {
      g.setNode(a.id, { width: AGENT_W, height: AGENT_H })
    }
  }

  // ── Spine edges from topology ─────────────────────────────────────
  for (const e of edges) {
    g.setEdge(e.source, e.target)
  }

  // ── Agent fan-out / fan-in edges ──────────────────────────────────
  if (hasInvoke && agents.length) {
    for (const a of agents) {
      g.setEdge('invoke_agents', a.id)
      g.setEdge(a.id, 'synthesize_response')
    }
    // Remove direct invoke→synthesize so layout routes through agents
    g.removeEdge('invoke_agents', 'synthesize_response')
  }

  dagre.layout(g)

  // ── Build React Flow nodes ────────────────────────────────────────
  const rfNodes = []

  for (const n of nodes) {
    const pos = g.node(n.id)
    if (!pos) continue
    const isCtrl = n.group === 'control'
    rfNodes.push({
      id:   n.id,
      type: isCtrl ? 'n8nControl' : 'n8nPipeline',
      position: { x: pos.x - pos.width / 2, y: pos.y - pos.height / 2 },
      data: {
        label:  n.label,
        emoji:  n.emoji,
        group:  n.group,
        nodeId: n.id,
        status: 'idle',
      },
      style: { width: pos.width, height: pos.height },
    })
  }

  for (const a of agents) {
    const pos = g.node(a.id)
    if (!pos) continue
    rfNodes.push({
      id:   a.id,
      type: 'n8nAgent',
      position: { x: pos.x - pos.width / 2, y: pos.y - pos.height / 2 },
      data: {
        label:    a.label,
        emoji:    a.emoji,
        group:    'agent',
        nodeId:   a.id,
        status:   'idle',
        // Sub-step state updated in real time by ReactFlowGraph
        planning:  'idle',
        rag:       'idle',
        ragChunks: 0,
        llm:       'idle',
      },
      style: { width: pos.width, height: pos.height },
    })
  }

  // ── Build React Flow edges ────────────────────────────────────────
  const rfEdges = []
  const edgeSet = new Set()

  for (const e of edges) {
    if (hasInvoke && agents.length
        && e.source === 'invoke_agents' && e.target === 'synthesize_response') {
      continue
    }
    const eid = `${e.source}->${e.target}`
    if (edgeSet.has(eid)) continue
    edgeSet.add(eid)
    rfEdges.push({
      id:         eid,
      source:     e.source,
      target:     e.target,
      animated:   false,
      style:      { stroke: e.conditional ? '#f59e0b' : '#6366f1', strokeWidth: 2 },
      label:      e.label || undefined,
      labelStyle: { fill: '#94a3b8', fontSize: 10 },
      type:       'smoothstep',
    })
  }

  if (hasInvoke && agents.length) {
    for (const a of agents) {
      const ein  = `invoke_agents->${a.id}`
      const eout = `${a.id}->synthesize_response`
      if (!edgeSet.has(ein)) {
        edgeSet.add(ein)
        rfEdges.push({
          id: ein, source: 'invoke_agents', target: a.id,
          animated: false,
          style: { stroke: '#6366f1', opacity: 0.5, strokeWidth: 1.5 },
          type: 'smoothstep',
        })
      }
      if (!edgeSet.has(eout)) {
        edgeSet.add(eout)
        rfEdges.push({
          id: eout, source: a.id, target: 'synthesize_response',
          animated: false,
          style: { stroke: '#6366f1', opacity: 0.5, strokeWidth: 1.5 },
          type: 'smoothstep',
        })
      }
    }
  }

  return { rfNodes, rfEdges }
}
