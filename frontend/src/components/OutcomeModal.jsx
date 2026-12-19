import React, { useState } from 'react'
import { Activity, X } from 'lucide-react'
import { api } from '../api'

const OUTCOME_TYPES = [
  { id: 'successful_downsize', label: 'Successful Downsize' },
  { id: 'savings_achieved', label: 'Monthly Savings Achieved' },
  { id: 'latency_alert', label: 'Latency Alert (Post-Change)' },
  { id: 'rollback', label: 'Rollback Required' },
  { id: 'failed_deployment', label: 'Failed Deployment' },
]

export function OutcomeModal({ recommendation, onClose, onCompleted }) {
  const [outcomeType, setOutcomeType] = useState('latency_alert')
  const [savingsActual, setSavingsActual] = useState(0)
  const [latencyDelta, setLatencyDelta] = useState(145)
  const [notes, setNotes] = useState(
    'P99 latency increased after downsizing trial. Engineer rolled back instance class.',
  )
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleTypeChange = (val) => {
    setOutcomeType(val)
    if (val === 'successful_downsize' || val === 'savings_achieved') {
      setSavingsActual(recommendation.estimated_monthly_savings)
      setLatencyDelta(2)
      setNotes(`Achieved simulated $${recommendation.estimated_monthly_savings}/mo savings with stable latency.`)
    } else {
      setSavingsActual(0)
      setLatencyDelta(145)
      setNotes('Post-change latency spike triggered rollback alert.')
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const res = await api.recordOutcome(recommendation.id, {
        outcome_type: outcomeType,
        monthly_savings_actual: Number(savingsActual || 0),
        latency_delta_ms: Number(latencyDelta || 0),
        notes: notes.trim(),
      })
      onCompleted?.(res)
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div className="surface-card w-full max-w-lg p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-violet-100 dark:bg-violet-500/20 text-violet-600 dark:text-violet-300 flex items-center justify-center shrink-0">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Record Outcome — {recommendation.resource_name}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Updates agent beliefs & caution levels for similar future recommendations
              </p>
            </div>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="pt-4 space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">Outcome Type</label>
            <select
              value={outcomeType}
              onChange={(e) => handleTypeChange(e.target.value)}
              className="input-field"
            >
              {OUTCOME_TYPES.map((o) => (
                <option key={o.id} value={o.id}>{o.label}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">Actual Savings ($/mo)</label>
              <input
                type="number"
                step="1"
                min="0"
                value={savingsActual}
                onChange={(e) => setSavingsActual(e.target.value)}
                className="input-field"
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">Latency Delta (ms)</label>
              <input
                type="number"
                step="1"
                value={latencyDelta}
                onChange={(e) => setLatencyDelta(e.target.value)}
                className="input-field"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">Outcome Notes</label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="input-field resize-none"
              required
            />
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-500/10 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-2.5 pt-1">
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={submitting} className="btn-primary">
              {submitting ? 'Updating Beliefs…' : 'Log Outcome & Learn'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
