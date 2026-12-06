import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Clock } from 'lucide-react';
import { api } from '../api/client';
import type { Evaluation, HumanReview, ReviewDecision } from '../types';
import { RiskScorePill, SeverityBadge, StatusBadge } from '../components/Badges';

export function HumanReviewPage() {
  const [pending, setPending] = useState<Evaluation[]>([]);
  const [history, setHistory] = useState<HumanReview[]>([]);
  const [selected, setSelected] = useState<Evaluation | null>(null);
  const [reviewerName, setReviewerName] = useState('Senior Compliance Auditor');
  const [decision, setDecision] = useState<ReviewDecision>('approved');
  const [comments, setComments] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [p, h] = await Promise.all([api.getPendingReviews(), api.getReviewHistory()]);
      setPending(p);
      setHistory(h);
      setSelected((prev) => p.find((item) => item.evaluation_id === prev?.evaluation_id) || p[0] || null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load review queue');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !comments.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.submitReview(selected.evaluation_id, {
        reviewer_name: reviewerName,
        decision,
        comments,
      });
      setComments('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit review');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Human-in-the-Loop Review Queue</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Review flagged or uncertain evaluations while preserving immutable original AI audit records
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 text-sm text-rose-600">{error}</div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading review queue...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Pending Queue List */}
          <div className="lg:col-span-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <span className="font-semibold text-sm flex items-center gap-2">
                <Clock className="w-4 h-4 text-amber-500" />
                Pending Reviews ({pending.length})
              </span>
            </div>
            <div className="divide-y divide-slate-200 dark:divide-slate-800 max-h-[520px] overflow-y-auto">
              {pending.length === 0 ? (
                <div className="p-8 text-center text-sm text-slate-500">
                  <CheckCircle2 className="w-8 h-8 mx-auto mb-2 text-emerald-500" />
                  All flagged calls have been reviewed.
                </div>
              ) : (
                pending.map((ev) => (
                  <button
                    key={ev.evaluation_id}
                    onClick={() => setSelected(ev)}
                    className={`w-full text-left p-4 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors space-y-1.5 ${
                      selected?.evaluation_id === ev.evaluation_id
                        ? 'bg-indigo-50/70 dark:bg-indigo-950/40 border-l-4 border-indigo-600'
                        : ''
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold">{ev.call_id}</span>
                      <RiskScorePill score={ev.risk_score} />
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={ev.overall_status} />
                      <span className="text-xs text-slate-500">
                        {ev.violations.length} violation(s)
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 line-clamp-2">{ev.summary}</p>
                  </button>
                ))
              )}
            </div>
          </div>

          {/* Selected Review Workspace */}
          <div className="lg:col-span-7 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
            {!selected ? (
              <div className="py-16 text-center text-sm text-slate-500">
                Select a pending evaluation on the left to review evidence and record a decision.
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="font-bold font-mono text-lg">{selected.call_id}</h2>
                      <StatusBadge status={selected.overall_status} />
                      <RiskScorePill score={selected.risk_score} />
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      Evaluation ID: {selected.evaluation_id} • Source: {selected.evaluation_source}
                    </div>
                  </div>
                  <Link
                    to={`/calls/${selected.call_id}`}
                    className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                  >
                    Open Full Transcript →
                  </Link>
                </div>

                <div className="space-y-2.5">
                  <div className="text-xs font-semibold uppercase text-slate-500">Detected Evidence</div>
                  {selected.violations.map((v, i) => (
                    <div
                      key={v.id || i}
                      className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-semibold text-indigo-500">
                          {v.policy_id} — {v.category}
                        </span>
                        <div className="flex items-center gap-2">
                          <SeverityBadge severity={v.severity} />
                          <span className="text-xs font-mono">Conf: {(v.confidence * 100).toFixed(0)}%</span>
                        </div>
                      </div>
                      <div className="text-xs italic border-l-2 border-rose-500 pl-2.5 py-1">
                        &ldquo;{v.evidence}&rdquo;
                      </div>
                      <p className="text-xs text-slate-500">{v.explanation}</p>
                    </div>
                  ))}
                  {selected.violations.length === 0 && (
                    <p className="text-xs text-slate-500">{selected.summary}</p>
                  )}
                </div>

                <form onSubmit={handleReviewSubmit} className="space-y-3 pt-3 border-t border-slate-200 dark:border-slate-800">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <input
                      type="text"
                      required
                      value={reviewerName}
                      onChange={(e) => setReviewerName(e.target.value)}
                      placeholder="Reviewer Name"
                      className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                    />
                    <select
                      value={decision}
                      onChange={(e) => setDecision(e.target.value as ReviewDecision)}
                      className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                    >
                      <option value="approved">Approve AI Finding</option>
                      <option value="rejected">Reject AI Finding</option>
                      <option value="escalated">Escalate Further</option>
                      <option value="needs_clarification">Needs Clarification</option>
                    </select>
                  </div>
                  <textarea
                    rows={3}
                    required
                    value={comments}
                    onChange={(e) => setComments(e.target.value)}
                    placeholder="Enter review rationale..."
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={submitting}
                    className="px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {submitting ? 'Saving Review...' : 'Record Human Review'}
                  </button>
                </form>
              </>
            )}
          </div>
        </div>
      )}

      {/* Review History Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-base">Immutable Review Audit History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Review ID</th>
                <th className="px-5 py-3">Call ID</th>
                <th className="px-5 py-3">Reviewer</th>
                <th className="px-5 py-3">Decision</th>
                <th className="px-5 py-3">Original Snapshot</th>
                <th className="px-5 py-3">Comments</th>
                <th className="px-5 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {history.map((h) => (
                <tr key={h.review_id}>
                  <td className="px-5 py-3 font-mono text-xs">{h.review_id}</td>
                  <td className="px-5 py-3 font-mono text-xs">
                    <Link to={`/calls/${h.call_id}`} className="text-indigo-500 hover:underline">
                      {h.call_id}
                    </Link>
                  </td>
                  <td className="px-5 py-3 text-xs">{h.reviewer_name}</td>
                  <td className="px-5 py-3 uppercase text-xs font-semibold">{h.decision}</td>
                  <td className="px-5 py-3 text-xs font-mono">
                    {h.original_status} ({h.original_risk_score})
                  </td>
                  <td className="px-5 py-3 text-xs max-w-xs truncate">{h.comments}</td>
                  <td className="px-5 py-3 text-xs text-slate-500">
                    {new Date(h.reviewed_at).toLocaleString()}
                  </td>
                </tr>
              ))}
              {history.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-slate-500">
                    No human reviews recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
