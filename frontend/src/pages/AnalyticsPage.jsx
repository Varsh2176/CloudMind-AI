import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, fmtCurrency } from '../api'

const COLORS = ['#6366f1', '#0ea5e9', '#8b5cf6', '#10b981', '#f59e0b']

export function AnalyticsPage({ refreshKey }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    api
      .getAnalytics()
      .then((res) => setData(res))
      .finally(() => setLoading(false))
  }, [refreshKey])

  if (loading || !data) {
    return <div className="surface-card p-8 text-center text-sm text-slate-500">Loading agent analytics…</div>
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {/* Confidence Histogram */}
        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Memory Confidence Visualization</h3>
          <p className="text-xs text-slate-500 mb-4">Distribution of stored Facts, Experiences & Beliefs</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.confidence_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', color: '#f8fafc', fontSize: '12px' }}
                />
                <Bar dataKey="count" name="Memories" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Memory Type Mix */}
        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Memory Architecture Mix</h3>
          <p className="text-xs text-slate-500 mb-4">Separation of Facts, Experiences & Beliefs</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.memory_type_distribution} dataKey="count" nameKey="type" cx="50%" cy="50%" innerRadius={52} outerRadius={84} paddingAngle={3}>
                  {data.memory_type_distribution.map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', color: '#f8fafc', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        {/* Learning Curve */}
        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Simulated Learning Curve (Interactions 1 → 20)
          </h3>
          <p className="text-xs text-slate-500 mb-4">Precision and belief confidence evolution</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.progression_simulated}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="step" tickFormatter={(v) => `#${v}`} tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  formatter={(v) => `${v}%`}
                  contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', color: '#f8fafc', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Line type="monotone" dataKey="precision" name="Precision %" stroke="#10b981" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="belief_confidence" name="Belief Confidence %" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Savings by Status */}
        <div className="surface-card p-5">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Monthly Savings by Agent Decision State</h3>
          <p className="text-xs text-slate-500 mb-4">USD/month across current recommendations</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.savings_by_status}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                <XAxis dataKey="status" tickFormatter={(s) => s.replace(/_/g, ' ')} tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis tickFormatter={(v) => `$${v}`} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  formatter={(v) => fmtCurrency(v)}
                  contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', color: '#f8fafc', fontSize: '12px' }}
                />
                <Bar dataKey="monthly_savings" name="Monthly Savings" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Team Caution Matrix */}
      <div className="surface-card p-5">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-1">Team Operational Caution Profile</h3>
        <p className="text-xs text-slate-500 mb-4">
          Derived dynamically from active constraints, negative incidents (latency alerts / rollbacks), and positive savings outcomes
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-[11px] uppercase tracking-wider text-slate-500">
                <th className="py-2.5 px-3">Team</th>
                <th className="py-2.5 px-3 text-center">Active Constraints</th>
                <th className="py-2.5 px-3 text-center">Neg. Outcomes</th>
                <th className="py-2.5 px-3 text-center">Pos. Outcomes</th>
                <th className="py-2.5 px-3 text-center">Memories</th>
                <th className="py-2.5 px-3 text-center">Avg Confidence</th>
                <th className="py-2.5 px-3 w-48">Caution Index</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800">
              {data.team_metrics.map((t) => (
                <tr key={t.team}>
                  <td className="py-3 px-3 font-semibold text-slate-900 dark:text-white">{t.team}</td>
                  <td className="py-3 px-3 text-center font-mono">{t.active_constraints}</td>
                  <td className="py-3 px-3 text-center font-mono text-rose-500">{t.negative_outcomes}</td>
                  <td className="py-3 px-3 text-center font-mono text-emerald-500">{t.positive_outcomes}</td>
                  <td className="py-3 px-3 text-center font-mono">{t.memories}</td>
                  <td className="py-3 px-3 text-center font-mono">{t.avg_confidence}%</td>
                  <td className="py-3 px-3">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            t.caution_index >= 60 ? 'bg-rose-500' : t.caution_index >= 35 ? 'bg-amber-500' : 'bg-emerald-500'
                          }`}
                          style={{ width: `${t.caution_index}%` }}
                        />
                      </div>
                      <span className="font-mono text-[11px] w-8 text-right">{t.caution_index}</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
