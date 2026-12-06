import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle, RefreshCw, ShieldCheck, ShieldX } from 'lucide-react';
import { api } from '../api/client';
import type { CallDetail, ReviewDecision } from '../types';
import { RiskScorePill, SeverityBadge, StatusBadge } from '../components/Badges';

function highlightTranscript(text: string, evidences: string[]): React.ReactNode {
  const valid = evidences.filter((e) => e && e.trim().length > 3);
  if (valid.length === 0) return text;

  const escaped = valid.map((e) => e.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
  const parts = text.split(regex);

  return parts.map((part, idx) => {
    const isMatch = valid.some((e) => e.toLowerCase() === part.toLowerCase());
    return isMatch ? (
      <mark key={idx} className="evidence-highlight">
        {part}
      </mark>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    );
  });
}

export function CallDetailPage() {
  const { callId } = useParams<{ callId: string }>();
  const [detail, setDetail] = useState<CallDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  const [reviewerName, setReviewerName] = useState('Compliance Reviewer');
  const [decision, setDecision] = useState<ReviewDecision>('approved');
  const [comments, setComments] = useState('');
  const [submittingReview, setSubmittingReview] = useState(false);

  const loadDetail = async () => {
    if (!callId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getCallDetail(callId);
      setDetail(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load call detail');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [callId]);

  const handleRunEval = async (force: boolean) => {
    if (!callId) return;
    setRunningEval(true);
    try {
      await api.runEvaluation(callId, force);
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed');
    } finally {
      setRunningEval(false);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail?.evaluation || !comments.trim()) return;
    setSubmittingReview(true);
    try {
      await api.submitReview(detail.evaluation.evaluation_id, {
        reviewer_name: reviewerName,
        decision,
        comments,
      });
      setComments('');
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review submission failed');
    } finally {
      setSubmittingReview(false);
    }
  };

  if (loading) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading call audit record...</div>;
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Link to="/calls" className="inline-flex items-center gap-1 text-sm text-indigo-500">
          <ArrowLeft className="w-4 h-4" /> Back to Calls
        </Link>
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300">
          {error || 'Call not found'}
        </div>
      </div>
    );
  }

  const ev = detail.evaluation;
  const evidences = ev ? ev.violations.map((v) => v.evidence) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link to="/calls" className="inline-flex items-center gap-1 text-xs text-indigo-500 hover:underline">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Call Management
          </Link>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold font-mono">{detail.call_id}</h1>
            <StatusBadge status={ev?.overall_status || detail.evaluation_status} />
            <RiskScorePill score={ev?.risk_score} />
          </div>
          <p className="text-xs text-slate-500">
            Agent: <span className="font-mono">{detail.agent_id}</span> ({detail.agent_name || 'Voice Agent'}) •
            Customer: <span className="font-mono">{detail.customer_id}</span> •{' '}
            {new Date(detail.call_timestamp).toLocaleString()}
          </p>
        </div>

        <button
          onClick={() => handleRunEval(Boolean(ev))}
          disabled={runningEval}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${runningEval ? 'animate-spin' : ''}`} />
          {ev ? 'Re-evaluate Call' : 'Run Evaluation'}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Transcript with Highlighted Evidence */}
        <div className="lg:col-span-6 space-y-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-base">Conversation Transcript</h2>
              <span className="text-xs text-slate-400">Format: {detail.source_format.toUpperCase()}</span>
            </div>
            <div className="p-4 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 whitespace-pre-wrap text-sm leading-relaxed font-sans">
              {highlightTranscript(detail.transcript_text, evidences)}
            </div>
          </div>

          {ev && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
              <h2 className="font-semibold text-base">Evaluation Provenance &amp; Invariants</h2>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="text-slate-400">Evaluation Source</div>
                  <div className="font-mono font-semibold mt-0.5">{ev.evaluation_source}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="text-slate-400">Model</div>
                  <div className="font-mono font-semibold mt-0.5">{ev.model_name || 'deterministic-only'}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="text-slate-400">Latency (Rule / LLM / Total)</div>
                  <div className="font-mono font-semibold mt-0.5">
                    {ev.rule_latency_ms}ms / {ev.llm_latency_ms}ms / {ev.latency_ms}ms
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="text-slate-400">Invariant Verification</div>
                  <div className="flex items-center gap-1 font-semibold mt-0.5">
                    {ev.invariant_passed ? (
                      <>
                        <ShieldCheck className="w-4 h-4 text-emerald-500" /> Passed
                      </>
                    ) : (
                      <>
                        <ShieldX className="w-4 h-4 text-rose-500" /> Failed
                      </>
                    )}
                  </div>
                </div>
              </div>
              {ev.invariant_notes.length > 0 && (
                <ul className="text-xs text-slate-500 list-disc pl-5 space-y-1">
                  {ev.invariant_notes.map((n, i) => (
                    <li key={i}>{n}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Right: Violations & Human Review */}
        <div className="lg:col-span-6 space-y-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
            <h2 className="font-semibold text-base">Audit Summary &amp; Violations</h2>
            {!ev ? (
              <p className="text-sm text-slate-500">This call has not been evaluated yet.</p>
            ) : (
              <>
                <p className="text-sm text-slate-700 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/40 p-3 rounded-lg">
                  {ev.summary}
                </p>

                {ev.violations.length === 0 ? (
                  <div className="flex items-center gap-2 p-4 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-sm">
                    <CheckCircle className="w-5 h-5" />
                    No policy violations detected.
                  </div>
                ) : (
                  <div className="space-y-3">
                    {ev.violations.map((v, idx) => (
                      <div
                        key={v.id || idx}
                        className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/60 space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300">
                              {v.policy_id}
                            </span>
                            <span className="font-semibold text-sm">{v.category}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <SeverityBadge severity={v.severity} />
                            <span className="text-xs font-mono text-slate-500">
                              Conf: {(v.confidence * 100).toFixed(0)}%
                            </span>
                          </div>
                        </div>

                        <div className="text-xs bg-rose-500/10 border-l-2 border-rose-500 px-3 py-2 rounded-r italic">
                          &ldquo;{v.evidence}&rdquo;
                        </div>
                        <p className="text-xs text-slate-600 dark:text-slate-400">{v.explanation}</p>
                        <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1">
                          <span>Layer: {v.detection_layer}</span>
                          <span className="font-medium text-indigo-600 dark:text-indigo-400">
                            Action: {v.recommended_action}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>

          {ev && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-base">Human Review Workflow</h2>
                <span className="text-xs text-slate-500">
                  {ev.requires_human_review ? 'Pending Review' : 'Reviewed / Cleared'}
                </span>
              </div>

              <form onSubmit={handleSubmitReview} className="space-y-3">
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
                    <option value="rejected">Reject AI Finding (Disputed)</option>
                    <option value="escalated">Escalate to Compliance Lead</option>
                    <option value="needs_clarification">Needs Clarification</option>
                  </select>
                </div>
                <textarea
                  rows={2}
                  required
                  value={comments}
                  onChange={(e) => setComments(e.target.value)}
                  placeholder="Add immutable reviewer comments (original audit findings are always preserved)..."
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                />
                <button
                  type="submit"
                  disabled={submittingReview}
                  className="px-4 py-2 rounded-lg text-sm font-medium bg-slate-900 dark:bg-indigo-600 text-white hover:opacity-90 disabled:opacity-50"
                >
                  {submittingReview ? 'Submitting...' : 'Submit Review Decision'}
                </button>
              </form>

              {ev.human_reviews.length > 0 && (
                <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                  <div className="text-xs font-semibold uppercase text-slate-500">Review History</div>
                  {ev.human_reviews.map((r) => (
                    <div key={r.review_id} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs space-y-1">
                      <div className="flex justify-between font-medium">
                        <span>
                          {r.reviewer_name} • <span className="uppercase text-indigo-500">{r.decision}</span>
                        </span>
                        <span className="text-slate-400">{new Date(r.reviewed_at).toLocaleString()}</span>
                      </div>
                      <p className="text-slate-600 dark:text-slate-300">{r.comments}</p>
                      <div className="text-[11px] text-slate-400">
                        Preserved Snapshot: status={r.original_status}, risk={r.original_risk_score}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
