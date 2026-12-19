import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  FlaskConical,
  Info,
  Play,
  ShieldCheck,
  ZapOff,
} from 'lucide-react'
import { api, fmtCurrency } from '../api'

export function SimulationPage() {
  const [sim, setSim] = useState(null)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [activeWeek, setActiveWeek] = useState(1)
  const [viewMode, setViewMode] = useState('compare') // compare | off | on

  useEffect(() => {
    api
      .getLatestSimulation()
      .then((res) => setSim(res))
      .finally(() => setLoading(false))
  }, [])

  const handleRun = async () => {
    setRunning(true)
    try {
      const res = await api.runSimulation()
      setSim(res)
      setActiveWeek(1)
    } finally {
      setRunning(false)
    }
  }

  if (loading && !sim) {
    return <div className="surface-card p-8 text-center text-sm text-slate-500">Loading 4-week simulation…</div>
  }

  const off = sim.comparison.memory_off
  const on = sim.comparison.memory_on
  const currentWeek = sim.weeks.find((w) => w.week === activeWeek) || sim.weeks[0]

  const metricRows = [
    { label: 'Repeated Recommendations', off: off.repeated_recommendations, on: on.repeated_recommendations, good: 'lower' },
    { label: 'Repeated Rejections', off: off.repeated_rejections, on: on.repeated_rejections, good: 'lower' },
    { label: 'Accepted Recommendations', off: off.accepted_recommendations, on: on.accepted_recommendations, good: 'higher' },
    { label: 'Est. Monthly Savings (Sim.)', off: fmtCurrency(off.estimated_monthly_savings), on: fmtCurrency(on.estimated_monthly_savings), good: 'higher' },
    { label: 'Constraints Identified', off: off.constraints_identified, on: on.constraints_identified, good: 'higher' },
    { label: 'Targeted Questions Asked', off: off.questions_asked, on: on.questions_asked, good: 'higher' },
  ]

  return (
    <div className="space-y-6">
      {/* Control Banner */}
      <div className="surface-card p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-indigo-200/80 dark:border-indigo-500/30">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            <FlaskConical className="w-4 h-4" />
            Hackathon Interactive Demonstration · Simulated Data
          </div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">
            4-Week Comparison: Memory OFF vs. Memory ON
          </h2>
          <p className="text-xs text-slate-600 dark:text-slate-400 max-w-2xl leading-relaxed">
            {sim.disclaimer}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <div className="flex p-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-medium">
            {[
              { id: 'compare', label: 'Side-by-Side' },
              { id: 'off', label: 'Memory OFF' },
              { id: 'on', label: 'Memory ON' },
            ].map((m) => (
              <button
                key={m.id}
                onClick={() => setViewMode(m.id)}
                className={`px-3 py-1.5 rounded-md transition ${
                  viewMode === m.id
                    ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm'
                    : 'text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
          <button onClick={handleRun} disabled={running} className="btn-primary bg-emerald-600 hover:bg-emerald-700">
            <Play className={`w-4 h-4 ${running ? 'animate-pulse' : ''}`} />
            {running ? 'Running…' : 'Run Simulation'}
          </button>
        </div>
      </div>

      {/* Explicit Simulated Notice */}
      <div className="p-3.5 rounded-xl bg-amber-50/80 dark:bg-amber-500/10 border border-amber-200/80 dark:border-amber-500/30 flex items-center gap-2.5 text-xs text-amber-800 dark:text-amber-300">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          <strong>Simulation Disclosure:</strong> All 4-week results and 1 / 5 / 20 interaction trajectories are generated from synthetic scenarios to demonstrate agent learning mechanics — not real-world production measurements.
        </span>
      </div>

      {/* Week Stepper */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        {sim.weeks.map((w) => {
          const active = activeWeek === w.week
          return (
            <button
              key={w.week}
              onClick={() => setActiveWeek(w.week)}
              className={`text-left p-4 rounded-xl border transition-all ${
                active
                  ? 'bg-indigo-50/80 dark:bg-indigo-500/15 border-indigo-500 shadow-sm'
                  : 'surface-card hover:border-slate-300 dark:hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className={`text-[11px] font-bold uppercase tracking-wider ${active ? 'text-indigo-700 dark:text-indigo-300' : 'text-slate-500'}`}>
                  Week {w.week}
                </span>
                <span className="text-[11px] font-mono text-slate-400">{w.date}</span>
              </div>
              <div className="text-sm font-semibold text-slate-900 dark:text-white leading-snug">
                {w.title}
              </div>
            </button>
          )
        })}
      </div>

      {/* Active Week Scenario & Side-by-Side Comparison */}
      <div className="surface-card p-6 space-y-5">
        <div className="space-y-1.5 border-b border-slate-200 dark:border-slate-800 pb-4">
          <div className="text-xs font-semibold text-indigo-600 dark:text-indigo-400">
            Week {currentWeek.week} Scenario · {currentWeek.date}
          </div>
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">{currentWeek.title}</h3>
          <p className="text-sm text-slate-600 dark:text-slate-300">{currentWeek.scenario}</p>
          <div className="mt-2 p-3 rounded-lg bg-slate-100 dark:bg-slate-900 text-xs text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-800">
            <span className="font-semibold">Engineer Input: </span>“{currentWeek.engineer_input}”
          </div>
        </div>

        <div className={`grid grid-cols-1 ${viewMode === 'compare' ? 'lg:grid-cols-2' : ''} gap-5`}>
          {/* Mode A: Memory OFF */}
          {(viewMode === 'compare' || viewMode === 'off') && (
            <div className="p-5 rounded-xl bg-rose-50/50 dark:bg-rose-500/5 border border-rose-200 dark:border-rose-500/30 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-rose-700 dark:text-rose-300 font-bold text-sm">
                  <ZapOff className="w-4 h-4" />
                  Mode A: Memory OFF
                </div>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300">
                  {currentWeek.memory_off.status}
                </span>
              </div>
              <p className="text-sm font-medium text-slate-800 dark:text-slate-100 leading-relaxed">
                {currentWeek.memory_off.agent_action}
              </p>
              <div className="p-3 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-rose-200/70 dark:border-rose-500/20 text-xs text-slate-600 dark:text-slate-300">
                <span className="font-semibold text-rose-700 dark:text-rose-300">Reasoning: </span>
                {currentWeek.memory_off.reasoning}
              </div>
              {currentWeek.memory_off.repeated_warning && (
                <div className="flex items-center gap-1.5 text-xs font-medium text-rose-700 dark:text-rose-400">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  Alert fatigue: repeated previously rejected recommendation
                </div>
              )}
            </div>
          )}

          {/* Mode B: Memory ON */}
          {(viewMode === 'compare' || viewMode === 'on') && (
            <div className="p-5 rounded-xl bg-emerald-50/50 dark:bg-emerald-500/5 border border-emerald-200 dark:border-emerald-500/30 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300 font-bold text-sm">
                  <Brain className="w-4 h-4" />
                  Mode B: Memory ON (CloudMind AI)
                </div>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300">
                  {currentWeek.memory_on.status}
                </span>
              </div>
              <p className="text-sm font-medium text-slate-800 dark:text-slate-100 leading-relaxed">
                {currentWeek.memory_on.agent_action}
              </p>
              <div className="p-3 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-emerald-200/70 dark:border-emerald-500/20 text-xs text-slate-600 dark:text-slate-300">
                <span className="font-semibold text-emerald-700 dark:text-emerald-300">Reasoning: </span>
                {currentWeek.memory_on.reasoning}
              </div>
              {currentWeek.memory_on.extracted_constraint && (
                <pre className="p-3 rounded-lg bg-slate-900 text-emerald-300 text-[11px] font-mono overflow-x-auto leading-relaxed">
                  {JSON.stringify(currentWeek.memory_on.extracted_constraint, null, 2)}
                </pre>
              )}
              <div className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                <ShieldCheck className="w-3.5 h-3.5" />
                Zero repeated rejections · belief bank updated
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Table & 1/5/20 Interaction Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-1">
            4-Week Aggregate Totals (Simulated)
          </h3>
          <p className="text-xs text-slate-500 mb-4">Cumulative impact across Weeks 1–4</p>
          <div className="divide-y divide-slate-200/70 dark:divide-slate-800 text-xs">
            <div className="grid grid-cols-3 pb-2 font-semibold text-slate-500 uppercase tracking-wider text-[10px]">
              <span>Metric</span>
              <span className="text-right text-rose-500">Mem OFF</span>
              <span className="text-right text-emerald-600 dark:text-emerald-400">Mem ON</span>
            </div>
            {metricRows.map((row) => (
              <div key={row.label} className="grid grid-cols-3 py-2.5 items-center">
                <span className="text-slate-700 dark:text-slate-300 font-medium">{row.label}</span>
                <span className="text-right font-mono text-rose-600 dark:text-rose-400 font-semibold">{row.off}</span>
                <span className="text-right font-mono text-emerald-600 dark:text-emerald-400 font-bold flex items-center justify-end gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  {row.on}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-1">
            Repeated Rejections (Interactions 1, 5, 20)
          </h3>
          <p className="text-xs text-slate-500 mb-4">Simulated cumulative alert fatigue</p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sim.progression_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="interaction" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="memory_off_repeated_rejections" name="Memory OFF" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                <Bar dataKey="memory_on_repeated_rejections" name="Memory ON" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-1">
            Precision Improvement (Interactions 1, 5, 20)
          </h3>
          <p className="text-xs text-slate-500 mb-4">Simulated recommendation accuracy %</p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sim.progression_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="interaction" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  formatter={(v) => `${v}%`}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Line type="monotone" dataKey="memory_off_precision_pct" name="Memory OFF" stroke="#f43f5e" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="memory_on_precision_pct" name="Memory ON" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}
