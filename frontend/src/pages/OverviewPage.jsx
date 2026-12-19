import React, { useEffect, useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  DollarSign,
  FlaskConical,
  HelpCircle,
  ShieldBan,
  Sparkles,
  TrendingDown,
} from 'lucide-react'
import { api, fmtCurrency, fmtDate } from '../api'
import { KpiCard } from '../components/KpiCard'
import { StatusBadge } from '../components/StatusBadge'

const SERVICE_COLORS = ['#6366f1', '#10b981', '#0ea5e9', '#f59e0b', '#8b5cf6']
const STATUS_COLORS = {
  pending: '#0ea5e9',
  needs_clarification: '#f59e0b',
  suppressed: '#6366f1',
  modified: '#f43f5e',
  accepted: '#10b981',
  rejected: '#64748b',
}

export function OverviewPage({ onNavigate, refreshKey }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .getOverview()
      .then((res) => {
        if (!cancelled) {
          setData(res)
          setError('')
        }
      })
      .catch((err) => !cancelled && setError(err.message))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [refreshKey])

  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4 animate-pulse">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="surface-card h-32 bg-slate-100/80 dark:bg-slate-800/50" />
        ))}
      </div>
    )
  }

  if (error) {
    return (
      <div className="surface-card p-6 border-rose-200 dark:border-rose-500/30 text-sm text-rose-700 dark:text-rose-300">
        Failed to load dashboard overview: {error}
      </div>
    )
  }

  const { kpis, charts, recent_decisions, recent_outcomes } = data

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-7 border border-indigo-500/20 shadow-card">
        <div className="absolute -right-12 -top-12 w-64 h-64 rounded-full bg-indigo-500/20 blur-3xl pointer-events-none" />
        <div className="relative flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-200 border border-indigo-400/30">
              <Sparkles className="w-3.5 h-3.5" />
              Persistent FinOps Memory · Active Date: {data.evaluation_date}
            </div>
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight">
              The Cloud-Cost Agent That Learns Why Not
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed">
              Unlike stateless cost tools that nag engineers with the same unsafe recommendations every week, CloudMind AI remembers operational reasons, generalizes across similar resources via targeted questions, enforces expiring freezes, and learns from real outcomes.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <button
              onClick={() => onNavigate('simulation')}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold bg-emerald-500 hover:bg-emerald-600 text-white transition shadow-sm"
            >
              <FlaskConical className="w-4 h-4" />
              Run 4-Week Simulation
            </button>
            <button
              onClick={() => onNavigate('recommendations')}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium bg-white/10 hover:bg-white/20 text-white border border-white/15 transition"
            >
              Review Queue
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* 6 Required KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        <KpiCard
          title="Total Monthly Cloud Spend"
          value={fmtCurrency(kpis.total_monthly_spend)}
          subtitle="Across 16 simulated EC2, RDS, S3 & EBS resources"
          badge="Simulated"
          icon={DollarSign}
          accent="indigo"
        />
        <KpiCard
          title="Potential Monthly Savings"
          value={fmtCurrency(kpis.potential_monthly_savings)}
          subtitle={`${fmtCurrency(kpis.potential_monthly_savings * 12)}/yr eligible deterministic savings`}
          badge={`${kpis.cautious_modified} cautious`}
          icon={TrendingDown}
          accent="emerald"
        />
        <KpiCard
          title="Recommendations Generated"
          value={kpis.recommendations_generated}
          subtitle={`${kpis.needs_clarification} awaiting targeted clarification`}
          icon={Sparkles}
          accent="sky"
        />
        <KpiCard
          title="Recommendations Accepted"
          value={kpis.recommendations_accepted}
          subtitle={`${fmtCurrency(kpis.accepted_monthly_savings)}/mo currently approved`}
          icon={CheckCircle2}
          accent="emerald"
        />
        <KpiCard
          title="Repeated Rejections Avoided"
          value={kpis.repeated_rejections_avoided}
          subtitle="Blocked automatically via learned memory constraints"
          icon={ShieldBan}
          accent="violet"
        />
        <KpiCard
          title="Active Constraints"
          value={kpis.active_constraints}
          subtitle={`${kpis.expired_constraints} expired · ${kpis.total_memories} stored memories (${kpis.avg_memory_confidence}% avg conf.)`}
          icon={CalendarClock}
          accent="amber"
        />
      </div>

      {/* Attention Callout if Clarification Needed */}
      {kpis.needs_clarification > 0 && (
        <button
          onClick={() => onNavigate('recommendations')}
          className="w-full text-left p-4 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 flex items-center justify-between gap-4 hover:bg-amber-100/70 dark:hover:bg-amber-500/15 transition"
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-amber-100 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300 flex items-center justify-center shrink-0">
              <HelpCircle className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-amber-900 dark:text-amber-200">
                {kpis.needs_clarification} resource{kpis.needs_clarification > 1 ? 's' : ''} need targeted clarification
              </div>
              <div className="text-xs text-amber-700 dark:text-amber-300/90">
                The agent detected similar-team workload patterns and paused before assuming constraints apply.
              </div>
            </div>
          </div>
          <span className="text-xs font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1 shrink-0">
            Answer now <ArrowRight className="w-3.5 h-3.5" />
          </span>
        </button>
      )}

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="surface-card p-5 xl:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Monthly Cloud Spend vs. Eligible Savings by Team
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Deterministic Python cost calculations (USD/month, simulated)
              </p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.cost_by_team} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="team" tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickFormatter={(v) => `$${v}`} />
                <Tooltip
                  formatter={(val) => fmtCurrency(val)}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="monthly_spend" name="Monthly Spend" fill="#6366f1" radius={[6, 6, 0, 0]} />
                <Bar dataKey="potential_savings" name="Eligible Savings" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Cost Distribution by Service</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">Simulated monthly spend share</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.cost_by_service}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={84}
                  paddingAngle={3}
                >
                  {charts.cost_by_service.map((_, idx) => (
                    <Cell key={idx} fill={SERVICE_COLORS[idx % SERVICE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(val) => fmtCurrency(val)}
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="surface-card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Agent Learning Progression (Simulated Trajectory)
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Precision & belief confidence as engineering feedback accumulates
            </p>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.learning_curve}>
                <defs>
                  <linearGradient id="precGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="confGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="stage" tick={{ fontSize: 11, fill: '#64748b' }} />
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
                <Area type="monotone" dataKey="precision" name="Recommendation Precision" stroke="#10b981" fill="url(#precGrad)" strokeWidth={2} />
                <Area type="monotone" dataKey="confidence" name="Memory Confidence" stroke="#6366f1" fill="url(#confGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-5">
          <div className="mb-4">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recommendation Status Breakdown</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              How the memory agent triages cost opportunities
            </p>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.recommendation_status} layout="vertical" margin={{ left: 24, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis
                  type="category"
                  dataKey="status"
                  width={120}
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickFormatter={(s) => s.replace(/_/g, ' ')}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" name="Recommendations" radius={[0, 6, 6, 0]}>
                  {charts.recommendation_status.map((entry, idx) => (
                    <Cell key={idx} fill={STATUS_COLORS[entry.status] || '#6366f1'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Resource Utilization Chart */}
      <div className="surface-card p-5">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Compute & Database Utilization (Simulated 30-Day Avg)
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Low-utilization resources qualify for downsizing checks — unless protected by operational memory
          </p>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.utilization} margin={{ top: 8, right: 8, left: 0, bottom: 28 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
              <XAxis
                dataKey="name"
                angle={-22}
                textAnchor="end"
                height={52}
                tick={{ fontSize: 10, fill: '#64748b' }}
              />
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
              <Bar dataKey="cpu" name="CPU %" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
              <Bar dataKey="memory" name="Memory %" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Recent Decisions & Outcomes */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="surface-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Recent Engineering Decisions</h3>
            <button onClick={() => onNavigate('decisions')} className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
              View all
            </button>
          </div>
          <div className="space-y-2.5">
            {recent_decisions.map((d) => (
              <div key={d.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200/70 dark:border-slate-800 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono font-semibold text-slate-900 dark:text-white">{d.resource_name}</span>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={d.decision} />
                    <span className="text-[11px] text-slate-400">{fmtDate(d.created_at)}</span>
                  </div>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 line-clamp-2">{d.explanation}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="surface-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Outcome Feedback Loop</h3>
            <button onClick={() => onNavigate('memory')} className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
              Inspect memories
            </button>
          </div>
          <div className="space-y-2.5">
            {recent_outcomes.map((o) => (
              <div key={o.id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200/70 dark:border-slate-800 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono font-semibold text-slate-900 dark:text-white">{o.resource_name}</span>
                  <StatusBadge
                    value={o.outcome_type === 'latency_alert' || o.outcome_type === 'rollback' ? 'high' : 'low'}
                    label={o.outcome_type.replace(/_/g, ' ')}
                  />
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400">{o.notes}</p>
                <p className="text-[11px] font-medium text-indigo-600 dark:text-indigo-400">{o.belief_update_summary}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
