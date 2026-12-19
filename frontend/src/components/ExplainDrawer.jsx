import React from 'react'
import { Brain, CalendarClock, Lightbulb, ShieldAlert, Sparkles, X } from 'lucide-react'
import { fmtCurrency } from '../api'
import { StatusBadge } from './StatusBadge'

export function ExplainDrawer({ recommendation, onClose }) {
  if (!recommendation) return null

  const confPct = Math.round((recommendation.confidence || 0) * 100)

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/50 backdrop-blur-sm">
      <div className="w-full max-w-lg bg-white dark:bg-[#111827] h-full shadow-2xl border-l border-slate-200 dark:border-slate-800 flex flex-col">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400 text-xs font-semibold uppercase tracking-wider mb-1">
              <Sparkles className="w-3.5 h-3.5" />
              Explainable AI Trace
            </div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white font-mono">
              {recommendation.resource_name}
            </h2>
            <div className="flex items-center gap-2 mt-2 flex-wrap">
              <StatusBadge value={recommendation.status} />
              <StatusBadge value={recommendation.risk_level} label={`${recommendation.risk_level} risk`} />
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Confidence: <span className="font-semibold text-slate-900 dark:text-white">{confPct}%</span>
              </span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Financial summary */}
          <div className="grid grid-cols-3 gap-3">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200/70 dark:border-slate-800">
              <div className="text-[10px] uppercase tracking-wider text-slate-500">Current</div>
              <div className="text-sm font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {fmtCurrency(recommendation.current_monthly_cost)}/mo
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200/70 dark:border-slate-800">
              <div className="text-[10px] uppercase tracking-wider text-slate-500">Target</div>
              <div className="text-sm font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {fmtCurrency(recommendation.recommended_monthly_cost)}/mo
              </div>
            </div>
            <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200/70 dark:border-emerald-500/30">
              <div className="text-[10px] uppercase tracking-wider text-emerald-700 dark:text-emerald-400">Savings</div>
              <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300 mt-0.5 tabular-nums">
                {fmtCurrency(recommendation.estimated_monthly_savings)}/mo
              </div>
            </div>
          </div>

          {/* Why Generated */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <Lightbulb className="w-3.5 h-3.5 text-sky-500" />
              Why It Was Generated (Deterministic Math)
            </div>
            <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed p-3.5 rounded-lg bg-slate-50 dark:bg-slate-900/70 border border-slate-200/60 dark:border-slate-800">
              {recommendation.why_generated}
            </p>
          </section>

          {/* Why Modified / Suppressed / Held */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <ShieldAlert className="w-3.5 h-3.5 text-indigo-500" />
              Why This Decision Status Was Applied
            </div>
            <p className="text-sm text-slate-800 dark:text-slate-200 leading-relaxed p-3.5 rounded-lg bg-indigo-50/70 dark:bg-indigo-500/10 border border-indigo-200/70 dark:border-indigo-500/30">
              {recommendation.why_status}
            </p>
          </section>

          {/* Applicable Constraints */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <CalendarClock className="w-3.5 h-3.5 text-amber-500" />
              Applicable Constraints ({recommendation.applicable_constraints?.length || 0})
            </div>
            {recommendation.applicable_constraints?.length > 0 ? (
              <div className="space-y-2">
                {recommendation.applicable_constraints.map((c) => (
                  <div key={c.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900 dark:text-white capitalize">
                        {c.constraint_type.replace(/_/g, ' ')}
                      </span>
                      <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                        scope: {c.scope} · {c.validity}
                      </span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-400">{c.reason}</p>
                    {c.expires_at && (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400 font-medium">
                        Expires: {c.expires_at}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 dark:text-slate-400 italic">
                No blocking constraints matched this resource as of {recommendation.evaluation_date}.
              </p>
            )}
          </section>

          {/* Retrieved Memories */}
          <section className="space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <Brain className="w-3.5 h-3.5 text-violet-500" />
              Recalled Agent Memories ({recommendation.related_memories?.length || 0})
            </div>
            {recommendation.related_memories?.length > 0 ? (
              <div className="space-y-2">
                {recommendation.related_memories.map((m) => (
                  <div key={m.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <StatusBadge value={m.memory_type} />
                      <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                        conf {Math.round(m.confidence * 100)}%
                      </span>
                    </div>
                    <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{m.content}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 dark:text-slate-400 italic">
                No historical memories matched this resource.
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}
