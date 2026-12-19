import React, { useEffect, useState } from 'react'
import { Activity, History } from 'lucide-react'
import { api, fmtCurrency, fmtDate } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState } from '../components/EmptyState'

export function DecisionsPage({ refreshKey }) {
  const [data, setData] = useState({ decisions: [], outcomes: [] })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    api
      .getDecisions()
      .then((res) => setData(res))
      .finally(() => setLoading(false))
  }, [refreshKey])

  if (loading) {
    return <div className="surface-card p-8 text-center text-sm text-slate-500">Loading decision history…</div>
  }

  return (
    <div className="space-y-6">
      {/* Decision Audit Log */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-indigo-500" />
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Engineer Decision Log ({data.decisions.length})
          </h2>
        </div>

        {data.decisions.length === 0 ? (
          <EmptyState icon={History} title="No decisions logged yet" description="Accept, reject, or postpone recommendations to build the decision audit trail." />
        ) : (
          <div className="space-y-3">
            {data.decisions.map((d) => (
              <div key={d.id} className="surface-card p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="font-mono text-sm font-bold text-slate-900 dark:text-white">{d.resource_name}</span>
                    <StatusBadge value={d.decision} />
                    <span className="text-xs text-slate-500">{d.team}</span>
                  </div>
                  <div className="flex items-center gap-2 text-[11px] font-mono text-slate-400">
                    <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                      {d.llm_mode}
                    </span>
                    <span>{fmtDate(d.created_at)}</span>
                  </div>
                </div>
                <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">
                  “{d.explanation}”
                </p>
                {d.extracted_constraint && (
                  <div className="space-y-1">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                      Extracted Operational Constraint (JSON)
                    </div>
                    <pre className="p-3 rounded-lg bg-slate-900 text-emerald-300 text-xs font-mono overflow-x-auto leading-relaxed">
                      {JSON.stringify(d.extracted_constraint, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Outcomes Log */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-violet-500" />
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Recorded Optimization Outcomes ({data.outcomes.length})
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {data.outcomes.map((o) => {
            const isNeg = ['latency_alert', 'rollback', 'failed_deployment'].includes(o.outcome_type)
            return (
              <div key={o.id} className="surface-card p-5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-sm font-bold text-slate-900 dark:text-white">{o.resource_name}</span>
                  <StatusBadge value={isNeg ? 'high' : 'low'} label={o.outcome_type.replace(/_/g, ' ')} />
                </div>
                <div className="flex gap-4 text-xs font-mono text-slate-600 dark:text-slate-300">
                  <span>Savings: <strong className="text-emerald-600 dark:text-emerald-400">{fmtCurrency(o.monthly_savings_actual)}/mo</strong></span>
                  <span>Latency Δ: <strong className={o.latency_delta_ms > 20 ? 'text-rose-500' : 'text-emerald-500'}>+{o.latency_delta_ms}ms</strong></span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">{o.notes}</p>
                <div className="p-2.5 rounded-lg bg-violet-50/70 dark:bg-violet-500/10 border border-violet-200/70 dark:border-violet-500/30 text-xs text-violet-800 dark:text-violet-300 font-medium">
                  Belief Update: {o.belief_update_summary}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
