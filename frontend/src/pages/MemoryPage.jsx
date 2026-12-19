import React, { useEffect, useState } from 'react'
import { Brain, Database, Search, Sparkles } from 'lucide-react'
import { api, fmtDate } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState } from '../components/EmptyState'

export function MemoryPage({ refreshKey }) {
  const [memories, setMemories] = useState([])
  const [meta, setMeta] = useState({ adapter_mode: 'local', bank_id: '' })
  const [typeFilter, setTypeFilter] = useState('all')
  const [teamFilter, setTeamFilter] = useState('all')
  const [loading, setLoading] = useState(true)

  const [query, setQuery] = useState('Should I downsize Payments databases?')
  const [querying, setQuerying] = useState(false)
  const [recallResults, setRecallResults] = useState(null)
  const [reflection, setReflection] = useState(null)

  useEffect(() => {
    setLoading(true)
    api
      .getMemories({ memory_type: typeFilter, team: teamFilter })
      .then((res) => {
        setMemories(res.items || [])
        setMeta({ adapter_mode: res.adapter_mode, bank_id: res.bank_id })
      })
      .finally(() => setLoading(false))
  }, [typeFilter, teamFilter, refreshKey])

  const handleRecall = async () => {
    if (!query.trim()) return
    setQuerying(true)
    try {
      const [rec, ref] = await Promise.all([
        api.recallMemories(query.trim()),
        api.reflectMemories(query.trim()),
      ])
      setRecallResults(rec.results || [])
      setReflection(ref)
    } finally {
      setQuerying(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Adapter Status + Live Recall / Reflect Console */}
      <div className="surface-card p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-violet-600 dark:text-violet-400">
              <Brain className="w-4 h-4" />
              Hindsight Memory Bank · Recall & Reflect
            </div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white mt-0.5">
              Query Facts, Experiences & Evolving Beliefs
            </h2>
          </div>
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-mono text-slate-700 dark:text-slate-300">
            <Database className="w-3.5 h-3.5 text-indigo-500" />
            {meta.adapter_mode === 'hindsight_live' ? 'hindsight_live' : 'local_sqlite_adapter'} · {meta.bank_id}
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleRecall()}
              placeholder="Ask memory bank (e.g., 'payments month-end settlement' or 'analytics latency')…"
              className="input-field pl-9"
            />
          </div>
          <button onClick={handleRecall} disabled={querying} className="btn-primary bg-violet-600 hover:bg-violet-700">
            <Sparkles className="w-4 h-4" />
            {querying ? 'Querying…' : 'Recall & Reflect'}
          </button>
        </div>

        {reflection && (
          <div className="p-4 rounded-xl bg-violet-50/80 dark:bg-violet-500/10 border border-violet-200 dark:border-violet-500/30 space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-violet-800 dark:text-violet-300">
              <span>Agent Reflection Synthesis</span>
              <span className="font-mono text-[11px] font-normal">
                {reflection.supporting_counts.beliefs} beliefs · {reflection.supporting_counts.experiences} experiences · {reflection.supporting_counts.facts} facts
              </span>
            </div>
            <p className="text-sm text-slate-800 dark:text-slate-100 leading-relaxed">
              {reflection.synthesis}
            </p>
            {recallResults?.length > 0 && (
              <div className="pt-2 flex flex-wrap gap-1.5">
                {recallResults.slice(0, 4).map((r) => (
                  <span
                    key={r.id}
                    className="text-[11px] px-2 py-0.5 rounded bg-white/80 dark:bg-slate-900/70 border border-violet-200/70 dark:border-violet-500/20 text-slate-700 dark:text-slate-300 font-mono"
                  >
                    [{r.memory_type}] {r.resource_name || r.team} (score {r.relevance_score})
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1.5 bg-white dark:bg-[#111827] p-1 rounded-xl border border-slate-200 dark:border-slate-800">
          {['all', 'fact', 'experience', 'belief'].map((t) => (
            <button
              key={t}
              onClick={() => setTypeFilter(t)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                typeFilter === t
                  ? 'bg-violet-600 text-white'
                  : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              {t === 'all' ? 'All Memories' : `${t}s`}
            </button>
          ))}
        </div>

        <select value={teamFilter} onChange={(e) => setTeamFilter(e.target.value)} className="input-field w-auto">
          <option value="all">All Teams</option>
          <option value="Payments">Payments</option>
          <option value="Platform">Platform</option>
          <option value="Analytics">Analytics</option>
          <option value="Core-API">Core-API</option>
        </select>
      </div>

      {/* Memory Cards */}
      {loading ? (
        <div className="surface-card p-8 text-center text-sm text-slate-500">Loading memory bank…</div>
      ) : memories.length === 0 ? (
        <EmptyState
          icon={Brain}
          title="No memories match filters"
          description="Make decisions or record outcomes in Recommendations to populate new experiences and beliefs."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {memories.map((m) => {
            const confPct = Math.round((m.confidence || 0) * 100)
            return (
              <div key={m.id} className="surface-card p-5 space-y-3 flex flex-col justify-between">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2">
                      <StatusBadge value={m.memory_type} />
                      {m.team && (
                        <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                          {m.team}
                        </span>
                      )}
                      {m.resource_name && (
                        <span className="text-[11px] font-mono text-indigo-600 dark:text-indigo-400">
                          {m.resource_name}
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] font-mono text-slate-400">
                      evidence ×{m.evidence_count}
                    </span>
                  </div>
                  <p className="text-sm text-slate-800 dark:text-slate-200 leading-relaxed">
                    {m.content}
                  </p>
                </div>

                <div className="space-y-2 pt-2 border-t border-slate-200/70 dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-slate-500 w-20">Confidence</span>
                    <div className="flex-1 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          confPct >= 85 ? 'bg-emerald-500' : confPct >= 70 ? 'bg-indigo-500' : 'bg-amber-500'
                        }`}
                        style={{ width: `${confPct}%` }}
                      />
                    </div>
                    <span className="text-[11px] font-mono font-semibold text-slate-700 dark:text-slate-200 w-9 text-right">
                      {confPct}%
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex flex-wrap gap-1">
                      {(m.tags || []).slice(0, 4).map((tag) => (
                        <span
                          key={tag}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 font-mono"
                        >
                          #{tag}
                        </span>
                      ))}
                    </div>
                    <span className="text-[10px] text-slate-400">{fmtDate(m.updated_at)}</span>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
