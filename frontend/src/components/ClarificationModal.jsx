import React, { useState } from 'react'
import { HelpCircle, X } from 'lucide-react'
import { api } from '../api'

export function ClarificationModal({ recommendation, onClose, onCompleted }) {
  const [explanation, setExplanation] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleAnswer = async (applies) => {
    setSubmitting(true)
    setError('')
    try {
      const res = await api.clarifyRecommendation(recommendation.id, {
        applies,
        explanation:
          explanation.trim() ||
          (applies
            ? `Confirmed ${recommendation.resource_name} shares the constraint from ${recommendation.similar_resource_ref}.`
            : `Confirmed ${recommendation.resource_name} does NOT share the constraint from ${recommendation.similar_resource_ref}.`),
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
      <div className="surface-card w-full max-w-lg p-6 shadow-2xl border-amber-300/60 dark:border-amber-500/40">
        <div className="flex items-start justify-between gap-3 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-lg bg-amber-100 dark:bg-amber-500/20 text-amber-600 dark:text-amber-300 flex items-center justify-center shrink-0">
              <HelpCircle className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Targeted Agent Question
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Generalization check for <span className="font-mono font-semibold">{recommendation.resource_name}</span>
              </p>
            </div>
          </div>
          <button onClick={onClose} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="pt-4 space-y-4">
          <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30">
            <p className="text-sm font-medium text-amber-900 dark:text-amber-200 leading-relaxed">
              “{recommendation.clarification_question}”
            </p>
            <p className="text-[11px] text-amber-700/90 dark:text-amber-300/80 mt-2">
              Instead of blindly assuming constraints apply to every sibling resource, the agent asks once and updates its memory bank based on your answer.
            </p>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-200">
              Optional context note
            </label>
            <textarea
              rows={2}
              value={explanation}
              onChange={(e) => setExplanation(e.target.value)}
              placeholder="e.g., Yes, month-end reconciliation queries this read-replica heavily."
              className="input-field resize-none"
            />
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-500/10 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3 pt-1">
            <button
              disabled={submitting}
              onClick={() => handleAnswer(false)}
              className="btn-secondary"
            >
              No, safe to optimize
            </button>
            <button
              disabled={submitting}
              onClick={() => handleAnswer(true)}
              className="btn-primary bg-amber-600 hover:bg-amber-700"
            >
              Yes, suppress it
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
