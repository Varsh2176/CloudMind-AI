import React, { useEffect, useState } from 'react'
import { Cloud, Database, HardDrive, Search, Server } from 'lucide-react'
import { api, fmtCurrency } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState } from '../components/EmptyState'

function UtilBar({ value, color = 'bg-sky-500' }) {
  const pct = Math.min(100, Math.max(0, Number(value || 0)))
  const barColor = pct < 25 ? 'bg-amber-500' : pct > 70 ? 'bg-rose-500' : color
  return (
    <div className="flex items-center gap-2 min-w-[92px]">
      <div className="flex-1 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-[11px] font-mono text-slate-600 dark:text-slate-300 w-9 text-right">
        {pct.toFixed(0)}%
      </span>
    </div>
  )
}

export function ResourcesPage({ refreshKey }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [team, setTeam] = useState('all')
  const [rtype, setRtype] = useState('all')
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .getResources({ team, resource_type: rtype, search })
      .then((res) => !cancelled && setItems(res.items || []))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [team, rtype, search, refreshKey])

  const totalSpend = items.reduce((s, r) => s + Number(r.monthly_cost || 0), 0)
  const totalSavings = items.reduce((s, r) => s + Number(r.estimated_monthly_savings || 0), 0)

  const getIcon = (t) => {
    if (t === 'database') return Database
    if (t === 'storage') return HardDrive
    return Server
  }

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="surface-card p-4 flex flex-col md:flex-row gap-3 md:items-center justify-between">
        <div className="flex flex-wrap gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search resource, workload, instance…"
              className="input-field pl-9"
            />
          </div>
          <select value={team} onChange={(e) => setTeam(e.target.value)} className="input-field w-auto">
            <option value="all">All Teams</option>
            <option value="Payments">Payments</option>
            <option value="Platform">Platform</option>
            <option value="Analytics">Analytics</option>
            <option value="Core-API">Core-API</option>
          </select>
          <select value={rtype} onChange={(e) => setRtype(e.target.value)} className="input-field w-auto">
            <option value="all">All Types</option>
            <option value="vm">EC2 / VMs</option>
            <option value="database">Databases (RDS)</option>
            <option value="storage">Storage (S3/EBS)</option>
          </select>
        </div>
        <div className="flex items-center gap-4 text-xs shrink-0">
          <div>
            <span className="text-slate-500 dark:text-slate-400">Spend: </span>
            <span className="font-bold text-slate-900 dark:text-white">{fmtCurrency(totalSpend)}/mo</span>
          </div>
          <div>
            <span className="text-slate-500 dark:text-slate-400">Est. Opp.: </span>
            <span className="font-bold text-emerald-600 dark:text-emerald-400">{fmtCurrency(totalSavings)}/mo</span>
          </div>
        </div>
      </div>

      {/* Table */}
      {loading ? (
        <div className="surface-card p-8 text-center text-sm text-slate-500">Loading simulated cloud inventory…</div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Cloud}
          title="No resources match your filters"
          description="Try clearing the search box or switching the team/type filters."
        />
      ) : (
        <div className="surface-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/60 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  <th className="py-3 px-4">Resource</th>
                  <th className="py-3 px-4">Team / Workload</th>
                  <th className="py-3 px-4">Class</th>
                  <th className="py-3 px-4">Criticality</th>
                  <th className="py-3 px-4">CPU / Storage</th>
                  <th className="py-3 px-4">Memory</th>
                  <th className="py-3 px-4 text-right">Cost / Mo</th>
                  <th className="py-3 px-4 text-right">Est. Savings</th>
                  <th className="py-3 px-4">Agent Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70 text-xs">
                {items.map((r) => {
                  const Icon = getIcon(r.resource_type)
                  return (
                    <tr key={r.id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 flex items-center justify-center shrink-0">
                            <Icon className="w-4 h-4" />
                          </div>
                          <div>
                            <div className="font-mono font-semibold text-slate-900 dark:text-white">{r.name}</div>
                            <div className="text-[11px] text-slate-500">{r.provider_service} · {r.region} · {r.environment}</div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="font-medium text-slate-800 dark:text-slate-200">{r.team}</div>
                        <div className="text-[11px] text-slate-500 capitalize">{r.workload_type.replace(/_/g, ' ')}</div>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                        {r.instance_class}
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge value={r.business_criticality} />
                      </td>
                      <td className="py-3.5 px-4">
                        <UtilBar
                          value={r.resource_type === 'storage' ? r.storage_utilization : r.cpu_utilization}
                          color="bg-sky-500"
                        />
                      </td>
                      <td className="py-3.5 px-4">
                        {r.resource_type === 'storage' ? (
                          <span className="text-[11px] text-slate-400">N/A</span>
                        ) : (
                          <UtilBar value={r.memory_utilization} color="bg-violet-500" />
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-right font-semibold text-slate-900 dark:text-white tabular-nums">
                        {fmtCurrency(r.monthly_cost)}
                      </td>
                      <td className="py-3.5 px-4 text-right tabular-nums">
                        {r.estimated_monthly_savings > 0 ? (
                          <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                            {fmtCurrency(r.estimated_monthly_savings)}
                          </span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge value={r.recommendation_status} />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
