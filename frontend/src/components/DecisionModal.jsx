import React, { useState } from 'react'
import { AlertCircle, CheckCircle2, Clock, Sparkles, X } from 'lucide-react'
import { api, fmtCurrency } from '../api'

const SAMPLE_REASONS = {
  reject: 'Do not downsize this database. It handles month-end settlement processing.',
  postpone: 'Freeze all production infrastructure changes until January 5 due to holiday peak.',
  accept: 'Safe optimization candidate — approved to proceed.',
}

export function DecisionModal({ recommendation, initialAction = 'reject', onClose, onCompleted }) {
  const [decision, setDecision] = useState(initialAction)
  const [explanation, setExplanation] = useState(SAMPLE_REASONS[initialAction] || '')
  const [expiresAt, setExpiresAt] = useState(initialAction === 'postpone' ? '2027-01-05' : '')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  const handleActionChange = (next) => {
    setDecision(next)
    setExplanation(SAMPLE_REASONS[next] || '')
    setExpiresAt(next === 'postpone' ? '2027-01-05' : '')
    setError('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (decision !== 'accept' && explanation.trim().length < 5) {
      setError('Please provide a short natural-language explanation so the agent can learn.')
      return
    }
    setSubmitting(true)
    setError('')
    try {
      const res = await api.decideRecommendation(recommendation.id, {
        decision,
        explanation: explanation.trim(),
        expires_at_override: decision === 'postpone' && expiresAt ? expiresAt : null,
      })
      setResult(res)
      onCompleted?.(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div className="surface-card w-full max-w-xl max-h-[90vh] overflow-y-auto p-6 shadow-2xl border-slate-200 dark:border-slate-700">
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Engineer Decision — {recommendation.resource_name}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              {recommendation.current_instance} → {recommendation.recommended_instance} · Est. savings{' '}
              <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                {fmtCurrency(recommendation.estimated_monthly_savings)}/mo
              </span>
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {result ? (
          <div className="pt-5 space-y-4">
            <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
              <div className="text-xs space-y-1">
                <p className="font-semibold text-emerald-800 dark:text-emerald-300">
                  Decision persisted & agent memory updated!
                </p>
                <p className="text-emerald-700 dark:text-emerald-300/90">
                  Extractor mode: <span className="font-mono font-semibold">{result.llm_mode}</span> · Memory adapter:{' '}
                  <span className="font-mono font-semibold">{result.memory_mode}</span>
                </p>
              </div>
            </div>

            {result.extracted_constraint && (
              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
                  Validated Structured Constraint Extracted
                </div>
                <pre className="p-3.5 rounded-lg bg-slate-900 text-emerald-300 text-xs font-mono overflow-x-auto leading-relaxed">
                  {JSON.stringify(result.extracted_constraint, null, 2)}
                </pre>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <button onClick={onClose} className="btn-primary">
                Done
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="pt-5 space-y-4">
            {/* Decision Selector */}
            <div className="grid grid-cols-3 gap-2">
              {[
                { id: 'accept', label: 'Accept', icon: CheckCircle2, cls: 'emerald' },
                { id: 'reject', label: 'Reject', icon: AlertCircle, cls: 'rose' },
                { id: 'postpone', label: 'Postpone', icon: Clock, cls: 'amber' },
              ].map((opt) => {
                const Icon = opt.icon
                const active = decision === opt.id
                const activeStyle =
                  opt.cls === 'emerald'
                    ? 'border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                    : opt.cls === 'rose'
                    ? 'border-rose-500 bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300'
                    : 'border-amber-500 bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300'
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => handleActionChange(opt.id)}
                    className={`flex items-center justify-center gap-2 py-2.5 px-3 rounded-lg border text-sm font-medium transition ${
                      active
                        ? activeStyle
                        : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    {opt.label}
                  </button>
                )
              })}
            </div>

            {/* Natural Language Explanation */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Natural-Language Explanation{' '}
                {decision !== 'accept' && <span className="text-rose-500">*</span>}
              </label>
              <textarea
                rows={3}
                value={explanation}
                onChange={(e) => setExplanation(e.target.value)}
                placeholder="Explain why (e.g., 'Do not downsize this database. It handles month-end settlement.')"
                className="input-field resize-none"
              />
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                The AI converts your explanation into a validated JSON operational constraint and updates team beliefs.
              </p>
            </div>

            {/* Optional Expiry Date */}
            {decision === 'postpone' && (
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  Freeze / Postpone Until Date
                </label>
                <input
                  type="date"
                  value={expiresAt}
                  onChange={(e) => setExpiresAt(e.target.value)}
                  className="input-field"
                />
              </div>
            )}

            {error && (
              <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 text-xs text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-2">
              <button type="button" onClick={onClose} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" disabled={submitting} className="btn-primary">
                {submitting ? 'Extracting & Saving…' : `Confirm ${decision.charAt(0).toUpperCase() + decision.slice(1)}`}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
