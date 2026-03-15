/**
 * GraphNode — a single execution node in the flow trace.
 *
 * States: idle | running | done | skipped | error
 * Variants: start | end | orchestrator | agent
 */

const STATUS_ICON = {
  idle:    '',
  running: '⏳',
  done:    '✅',
  skipped: '⊘',
  error:   '❌',
}

export default function GraphNode({
  label, emoji, status = 'idle', subtitle, detail, variant = 'agent', small,
}) {
  return (
    <div className={`gnode ${variant} status-${status}${small ? ' gnode-sm' : ''}`}>
      <div className="gnode-icon">{emoji}</div>
      <div className="gnode-body">
        <div className="gnode-label">
          {label}
          {STATUS_ICON[status] && (
            <span className="gnode-status-icon">{STATUS_ICON[status]}</span>
          )}
        </div>
        {subtitle && <div className="gnode-sub">{subtitle}</div>}
        {detail  && <div className="gnode-detail">{detail}</div>}
      </div>
    </div>
  )
}
