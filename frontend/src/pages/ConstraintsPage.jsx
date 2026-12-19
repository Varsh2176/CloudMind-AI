import React, { useEffect, useState } from 'react'
import { CalendarClock, Clock, Plus, Trash2 } from 'lucide-react'
import { api } from '../api'
import { StatusBadge } from '../components/StatusBadge'

export function ConstraintsPage({ onDataChanged, refreshKey }) {
  const [items, setItems] = useState([])
  const [evalDate, setEvalDate] = useState('2026-12-18')
  const [statusFilter, setStatusFilter] = useState('all')
  const [banner, setBanner] = useState('')
  const [showAdd, setShowAdd] = useState(false)
  const [form, setForm] = useState({
    constraint_type: 'deployment_freeze',
    scope: 'team',
    team: 'Core-API',
    resource_name: '',
    reason: 'Q1 security audit freeze window',
    validity: 'temporary',
    expires_at: '2027-01-20',
  })

  const fetchAll = () => {
    api.getConstraints(statusFilter).then((res) => {
      setItems(res.items || [])
      setEvalDate(res.evaluation_date || '2026-12-18')
    })
  }

  useEffect(() => {
    fetchAll()
  }, [statusFilter, refreshKey])

  const handleSimulateDate = async (targetDate) => {
    const res = await api.simulateDate(targetDate)
    setEvalDate(res.evaluation_date)
    if (res.reactivated_count > 0) {
      setBanner(
        `Evaluated as of ${res.evaluation_date}: temporary constraint expired and automatically reactivated ${res.reactivated_resources.join(', ')}!`,
      )
    } else {
      setBanner(`Evaluated as of ${res.evaluation_date}. ${res.expired_constraints} expired constraint(s).`)
    }
    fetchAll()
    onDataChanged?.()
  }

  const handleAdd = async (e) => {
    e.preventDefault()
    await api.createConstraint({
      ...form,
      resource_name: form.scope === 'resource' ? form.resource_name : null,
      expires_at: form.validity === 'temporary' ? form.expires_at : null,
    })
    setShowAdd(false)
    fetchAll()
    onDataChanged?.()
  }

  const handleDelete = async (id) => {
    await api.deleteConstraint(id)
    fetchAll()
    onDataChanged?.()
  }

  return (
    <div className="space-y-5">
      {/* Interactive Date Simulation Control */}
      <div className="surface-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-amber-200/80 dark:border-amber-500/30">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-600 dark:text-amber-400">
            <Clock className="w-4 h-4" />
            Temporary Constraint Expiry Simulator
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-400 max-w-xl">
            Test automatic reactivation after expiration! Jump past <strong>2027-01-05</strong> to watch the Platform holiday freeze expire and <span className="font-mono">checkout-api-prod</span> return to Ready for Review.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => handleSimulateDate('2026-12-18')}
            className={`btn-secondary text-xs ${evalDate === '2026-12-18' ? 'border-indigo-500 text-indigo-600 dark:text-indigo-400' : ''}`}
          >
            Dec 18, 2026 (Freeze Active)
          </button>
          <button
            onClick={() => handleSimulateDate('2027-01-06')}
            className={`btn-primary text-xs bg-amber-600 hover:bg-amber-700 ${evalDate === '2027-01-06' ? 'ring-2 ring-amber-400' : ''}`}
          >
            Jan 6, 2027 (Post-Freeze)
          </button>
          <input
            type="date"
            value={evalDate}
            onChange={(e) => e.target.value && handleSimulateDate(e.target.value)}
            className="input-field w-auto text-xs"
          />
        </div>
      </div>

      {banner && (
        <div className="p-3.5 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30 text-xs font-medium text-emerald-800 dark:text-emerald-300">
          {banner}
        </div>
      )}

      {/* Filter & Add */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1.5 bg-white dark:bg-[#111827] p-1 rounded-xl border border-slate-200 dark:border-slate-800">
          {['all', 'active', 'expired'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                statusFilter === st
                  ? 'bg-indigo-600 text-white'
                  : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
        <button onClick={() => setShowAdd(!showAdd)} className="btn-primary text-xs">
          <Plus className="w-4 h-4" />
          Add Freeze / Rule
        </button>
      </div>

      {/* Add Form */}
      {showAdd && (
        <form onSubmit={handleAdd} className="surface-card p-5 grid grid-cols-1 md:grid-cols-3 gap-3">
          <select value={form.constraint_type} onChange={(e) => setForm({ ...form, constraint_type: e.target.value })} className="input-field">
            <option value="deployment_freeze">Deployment Freeze</option>
            <option value="scheduled_workload">Scheduled Workload</option>
            <option value="security_audit">Security Audit</option>
            <option value="critical_workload">Critical Workload</option>
          </select>
          <select value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value })} className="input-field">
            <option value="team">Team Scope</option>
            <option value="resource">Single Resource</option>
            <option value="global">Global</option>
          </select>
          <select value={form.team} onChange={(e) => setForm({ ...form, team: e.target.value })} className="input-field">
            <option value="Payments">Payments</option>
            <option value="Platform">Platform</option>
            <option value="Analytics">Analytics</option>
            <option value="Core-API">Core-API</option>
          </select>
          <input
            type="text"
            placeholder="Reason"
            value={form.reason}
            onChange={(e) => setForm({ ...form, reason: e.target.value })}
            className="input-field md:col-span-2"
            required
          />
          <input
            type="date"
            value={form.expires_at}
            onChange={(e) => setForm({ ...form, expires_at: e.target.value })}
            className="input-field"
          />
          <div className="md:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowAdd(false)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Save Constraint</button>
          </div>
        </form>
      )}

      {/* Constraint Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {items.map((c) => (
          <div
            key={c.id}
            className={`surface-card p-5 space-y-3 ${!c.is_active ? 'opacity-70' : ''}`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2 flex-wrap">
                <CalendarClock className={`w-4 h-4 ${c.is_active ? 'text-indigo-500' : 'text-slate-400'}`} />
                <span className="text-sm font-bold text-slate-900 dark:text-white capitalize">
                  {c.constraint_type.replace(/_/g, ' ')}
                </span>
                <StatusBadge value={c.is_active ? 'active' : 'expired'} />
              </div>
              <button
                onClick={() => handleDelete(c.id)}
                title="Delete constraint"
                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{c.reason}</p>
            <div className="flex flex-wrap gap-2 text-[11px] font-mono text-slate-500 dark:text-slate-400 pt-2 border-t border-slate-200/70 dark:border-slate-800">
              <span>scope: <strong>{c.scope}</strong></span>
              {c.team && <span>· team: <strong>{c.team}</strong></span>}
              {c.resource_name && <span>· res: <strong>{c.resource_name}</strong></span>}
              <span>· validity: <strong>{c.validity}</strong></span>
              {c.expires_at && (
                <span className={c.is_active ? 'text-amber-600 dark:text-amber-400' : 'text-slate-400'}>
                  · expires: <strong>{c.expires_at}</strong>
                </span>
              )}
              <span>· conf: <strong>{Math.round((c.confidence || 0) * 100)}%</strong></span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
