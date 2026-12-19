import React, { useEffect, useState } from 'react'
import {
  Activity,
  CheckCircle2,
  Clock,
  Eye,
  HelpCircle,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  XCircle,
} from 'lucide-react'
import { api, fmtCurrency } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState } from '../components/EmptyState'
import { DecisionModal } from '../components/DecisionModal'
import { ClarificationModal } from '../components/ClarificationModal'
import { OutcomeModal } from '../components/OutcomeModal'
import { ExplainDrawer } from '../components/ExplainDrawer'

const TABS = [
  { id: 'all', label: 'All' },
  { id: 'pending', label: 'Ready' },
  { id: 'needs_clarification', label: 'Needs Clarification' },
  { id: 'modified', label: 'Cautious' },
  { id: 'suppressed', label: 'Suppressed' },
  { id: 'accepted', label: 'Accepted' },
]

export function RecommendationsPage({ onDataChanged, refreshKey }) {
  const [items, setItems] = useState([])
  const [evalDate, setEvalDate] = useState('')
  const [activeTab, setActiveTab] = useState('all')
  const [loading, setLoading] = useState(true)
  const [reevaluating, setReevaluating] = useState(false)

  const [decisionTarget, setDecisionTarget] = useState(null)
  const [decisionAction, setDecisionAction] = useState('reject')
  const [clarifyTarget, setClarifyTarget] = useState(null)
  const [outcomeTarget, setOutcomeTarget] = useState(null)
  const [explainTarget, setExplainTarget] = useState(null)

  const fetchList = () => {
    setLoading(true)
    api
      .getRecommendations()
      .then((res) => {
        setItems(res.items || [])
        setEvalDate(res.evaluation_date || '')
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchList()
  }, [refreshKey])

  const handleReevaluate = async () => {
    setReevaluating(true)
    try {
      await api.reevaluateRecommendations()
      fetchList()
      onDataChanged?.()
    } finally {
      setReevaluating(false)
    }
  }

  const filtered = activeTab === 'all' ? items : items.filter((i) => i.status === activeTab)

  const countFor = (tabId) =>
    tabId === 'all' ? items.length : items.filter((i) => i.status === tabId).length

  return (
    <div className="space-y-5">
      {/* Header Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5 bg-white dark:bg-[#111827] p-1 rounded-xl border border-slate-200 dark:border-slate-800">
          {TABS.map((t) => {
            const active = activeTab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition flex items-center gap-1.5 ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {t.label}
                <span
                  className={`px-1.5 py-0.2 rounded-full text-[10px] ${
                    active ? 'bg-white/20 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-500'
                  }`}
                >
                  {countFor(t.id)}
                </span>
              </button>
            )
          })}
        </div>

        <div className="flex items-center gap-2.5">
          {evalDate && (
            <span className="text-xs text-slate-500 dark:text-slate-400 font-mono">
              Eval date: {evalDate}
            </span>
          )}
          <button onClick={handleReevaluate} disabled={reevaluating} className="btn-secondary">
            <RefreshCw className={`w-3.5 h-3.5 ${reevaluating ? 'animate-spin' : ''}`} />
            Re-run Agent
          </button>
        </div>
      </div>

      {/* Cards */}
      {loading ? (
        <div className="surface-card p-8 text-center text-sm text-slate-500">
          Evaluating resources against memory bank…
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Sparkles}
          title="No recommendations in this category"
          description="Switch tabs or re-run the agent to inspect other recommendations."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {filtered.map((rec) => {
            const confPct = Math.round((rec.confidence || 0) * 100)
            return (
              <div
                key={rec.id}
                className={`surface-card p-5 transition-all ${
                  rec.status === 'needs_clarification'
                    ? 'border-amber-300/80 dark:border-amber-500/40'
                    : rec.status === 'modified'
                    ? 'border-rose-300/70 dark:border-rose-500/35'
                    : ''
                }`}
              >
                <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-4">
                  <div className="space-y-2.5 flex-1 min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <span className="text-sm font-bold font-mono text-slate-900 dark:text-white">
                        {rec.resource_name}
                      </span>
                      <StatusBadge value={rec.status} />
                      <StatusBadge value={rec.risk_level} label={`${rec.risk_level} risk`} />
                      <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                        {rec.team} · {rec.provider_service} · {rec.environment}
                      </span>
                    </div>

                    <div className="text-xs font-mono text-slate-600 dark:text-slate-300">
                      {rec.current_instance} <span className="text-indigo-500 mx-1">→</span> {rec.recommended_instance}
                      <span className="text-slate-400 mx-2">·</span>
                      Util: <span className="font-semibold">{rec.utilization_pct}%</span>
                      <span className="text-slate-400 mx-2">·</span>
                      Confidence: <span className="font-semibold">{confPct}%</span>
                    </div>

                    {/* Targeted Question Callout */}
                    {rec.status === 'needs_clarification' && rec.clarification_question && (
                      <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 flex items-start gap-2.5 text-xs">
                        <HelpCircle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                        <div>
                          <span className="font-semibold text-amber-900 dark:text-amber-200">
                            Targeted Question:{' '}
                          </span>
                          <span className="text-amber-800 dark:text-amber-300">
                            “{rec.clarification_question}”
                          </span>
                        </div>
                      </div>
                    )}

                    {/* Cautious Callout */}
                    {rec.status === 'modified' && (
                      <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 flex items-start gap-2.5 text-xs">
                        <ShieldAlert className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                        <span className="text-rose-800 dark:text-rose-200">{rec.why_status}</span>
                      </div>
                    )}

                    {/* Default Explanation */}
                    {rec.status !== 'modified' && (
                      <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                        {rec.why_status}
                      </p>
                    )}
                  </div>

                  {/* Right Financial & Actions Column */}
                  <div className="flex flex-col sm:flex-row xl:flex-col items-start sm:items-center xl:items-end justify-between gap-3 shrink-0 xl:min-w-[230px]">
                    <div className="text-left xl:text-right">
                      <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                        {fmtCurrency(rec.estimated_monthly_savings)}
                        <span className="text-xs font-normal text-slate-500">/mo</span>
                      </div>
                      <div className="text-[11px] text-slate-500 tabular-nums">
                        {fmtCurrency(rec.estimated_annual_savings)}/yr ({fmtCurrency(rec.current_monthly_cost)} → {fmtCurrency(rec.recommended_monthly_cost)})
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-1.5 justify-start xl:justify-end">
                      {rec.status === 'needs_clarification' ? (
                        <button
                          onClick={() => setClarifyTarget(rec)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-700 text-white transition"
                        >
                          <HelpCircle className="w-3.5 h-3.5" />
                          Answer Question
                        </button>
                      ) : (
                        <>
                          {rec.status !== 'accepted' && (
                            <button
                              onClick={() => {
                                setDecisionAction('accept')
                                setDecisionTarget(rec)
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/30 transition"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              Accept
                            </button>
                          )}
                          <button
                            onClick={() => {
                              setDecisionAction('reject')
                              setDecisionTarget(rec)
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/30 transition"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            Reject
                          </button>
                          <button
                            onClick={() => {
                              setDecisionAction('postpone')
                              setDecisionTarget(rec)
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200 hover:bg-amber-100 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-500/30 transition"
                          >
                            <Clock className="w-3.5 h-3.5" />
                            Postpone
                          </button>
                        </>
                      )}

                      <button
                        onClick={() => setOutcomeTarget(rec)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-violet-50 text-violet-700 border border-violet-200 hover:bg-violet-100 dark:bg-violet-500/10 dark:text-violet-300 dark:border-violet-500/30 transition"
                      >
                        <Activity className="w-3.5 h-3.5" />
                        Outcome
                      </button>
                      <button
                        onClick={() => setExplainTarget(rec)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700 transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        Why?
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* Modals & Drawer */}
      {decisionTarget && (
        <DecisionModal
          recommendation={decisionTarget}
          initialAction={decisionAction}
          onClose={() => setDecisionTarget(null)}
          onCompleted={() => {
            fetchList()
            onDataChanged?.()
          }}
        />
      )}
      {clarifyTarget && (
        <ClarificationModal
          recommendation={clarifyTarget}
          onClose={() => setClarifyTarget(null)}
          onCompleted={() => {
            fetchList()
            onDataChanged?.()
          }}
        />
      )}
      {outcomeTarget && (
        <OutcomeModal
          recommendation={outcomeTarget}
          onClose={() => setOutcomeTarget(null)}
          onCompleted={() => {
            fetchList()
            onDataChanged?.()
          }}
        />
      )}
      {explainTarget && (
        <ExplainDrawer recommendation={explainTarget} onClose={() => setExplainTarget(null)} />
      )}
    </div>
  )
}
