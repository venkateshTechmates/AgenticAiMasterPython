/**
 * useGraphTopology — fetch the LangGraph topology from the backend once.
 *
 * Returns { nodes, edges, agents, mermaid, loading, error }
 */
import { useState, useEffect } from 'react'

export default function useGraphTopology() {
  const [data, setData] = useState({
    nodes: [],
    edges: [],
    agents: [],
    mermaid: '',
    loading: true,
    error: null,
  })

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const res = await fetch('/v1/graph/topology')
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const json = await res.json()
        if (!cancelled) {
          setData({
            nodes: json.nodes ?? [],
            edges: json.edges ?? [],
            agents: json.specialist_agents ?? [],
            mermaid: json.mermaid ?? '',
            loading: false,
            error: null,
          })
        }
      } catch (err) {
        if (!cancelled) {
          setData(prev => ({ ...prev, loading: false, error: err.message }))
        }
      }
    })()
    return () => { cancelled = true }
  }, [])

  return data
}
