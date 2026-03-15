/**
 * MermaidGraph — renders the LangGraph topology as a static Mermaid diagram.
 *
 * Uses the Mermaid string produced by LangGraph's `graph.draw_mermaid()`,
 * which is fetched from /v1/graph/topology alongside the JSON.
 */
import { useEffect, useRef, useState } from 'react'
import mermaid from 'mermaid'
import useGraphTopology from '../hooks/useGraphTopology.js'

// Configure mermaid for dark theme
mermaid.initialize({
  startOnLoad: false,
  theme: 'dark',
  themeVariables: {
    primaryColor: '#6366f1',
    primaryTextColor: '#e2e8f0',
    primaryBorderColor: '#818cf8',
    lineColor: '#64748b',
    secondaryColor: '#1e293b',
    tertiaryColor: '#0f172a',
    fontSize: '14px',
  },
  flowchart: {
    curve: 'basis',
    padding: 20,
    nodeSpacing: 40,
    rankSpacing: 50,
    htmlLabels: true,
  },
  securityLevel: 'loose',
})

export default function MermaidGraph() {
  const { mermaid: mermaidSrc, loading, error } = useGraphTopology()
  const containerRef = useRef(null)
  const [svgHtml, setSvgHtml] = useState('')
  const [renderError, setRenderError] = useState(null)

  useEffect(() => {
    if (!mermaidSrc || loading) return

    let cancelled = false
    ;(async () => {
      try {
        // mermaid.render needs a unique id each call
        const id = `mermaid-${Date.now()}`
        const { svg } = await mermaid.render(id, mermaidSrc)
        if (!cancelled) {
          setSvgHtml(svg)
          setRenderError(null)
        }
      } catch (err) {
        if (!cancelled) setRenderError(err.message)
      }
    })()
    return () => { cancelled = true }
  }, [mermaidSrc, loading])

  if (loading) {
    return (
      <div className="mermaid-loading">
        <div className="rf-spinner" />
        <p>Loading graph…</p>
      </div>
    )
  }

  if (error || renderError) {
    return (
      <div className="mermaid-error">
        <p>⚠️ {error || renderError}</p>
      </div>
    )
  }

  if (!mermaidSrc) {
    return (
      <div className="mermaid-empty">
        <p>No Mermaid diagram available from the backend.</p>
      </div>
    )
  }

  return (
    <div className="mermaid-container">
      <div className="mermaid-header">
        <span className="mermaid-title">📊 LangGraph Static Topology</span>
        <button
          className="mermaid-copy-btn"
          onClick={() => {
            navigator.clipboard.writeText(mermaidSrc)
              .then(() => alert('Mermaid source copied!'))
              .catch(() => {})
          }}
          title="Copy Mermaid source"
        >
          📋 Copy Source
        </button>
      </div>
      <div
        className="mermaid-svg"
        ref={containerRef}
        dangerouslySetInnerHTML={{ __html: svgHtml }}
      />
      <details className="mermaid-source">
        <summary>View Mermaid source</summary>
        <pre><code>{mermaidSrc}</code></pre>
      </details>
    </div>
  )
}
