const AGENT_META = {
  search_agent:         { label: 'Search',         emoji: '🔍', color: '#3b82f6' },
  catalog_agent:        { label: 'Catalog',        emoji: '📦', color: '#8b5cf6' },
  recommendation_agent: { label: 'Recommend',      emoji: '⭐', color: '#f59e0b' },
  order_agent:          { label: 'Orders',         emoji: '📋', color: '#10b981' },
  support_agent:        { label: 'Support',        emoji: '🎧', color: '#06b6d4' },
  pricing_agent:        { label: 'Pricing',        emoji: '💰', color: '#84cc16' },
  fraud_agent:          { label: 'Fraud',          emoji: '🛡️', color: '#ef4444' },
  analytics_agent:      { label: 'Analytics',      emoji: '📊', color: '#f97316' },
  orchestrator:         { label: 'Orchestrator',   emoji: '🧠', color: '#6366f1' },
}

export default function AgentBadge({ name }) {
  const meta = AGENT_META[name] ?? { label: name, emoji: '🤖', color: '#6b7280' }
  return (
    <span
      className="agent-badge"
      style={{ borderColor: meta.color, color: meta.color }}
      title={`Handled by ${meta.label} agent`}
    >
      {meta.emoji} {meta.label}
    </span>
  )
}
