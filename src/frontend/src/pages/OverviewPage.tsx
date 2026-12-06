import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Gauge,
  PhoneCall,
  Play,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import type { AnalyticsOverview, CallSummary, TrendPoint, ViolationAnalytics } from '../types';
import { RiskScorePill, StatusBadge } from '../components/Badges';
import { UploadModal } from '../components/UploadModal';

export function OverviewPage() {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [violStats, setViolStats] = useState<ViolationAnalytics | null>(null);
  const [flaggedCalls, setFlaggedCalls] = useState<CallSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [runningBatch, setRunningBatch] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, tr, vs, callsRes] = await Promise.all([
        api.getOverview(),
        api.getTrends(),
        api.getViolationAnalytics(),
        api.getCalls({ page: 1, page_size: 6, sort_by: 'risk_score', sort_order: 'desc' }),
      ]);
      setOverview(ov);
      setTrends(tr);
      setViolStats(vs);
      setFlaggedCalls(callsRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load overview');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleBatchPending = async () => {
    setRunningBatch(true);
    try {
      await api.runBatchEvaluation({ only_pending: true, batch_size: 100 });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch evaluation failed');
    } finally {
      setRunningBatch(false);
    }
  };

  if (loading && !overview) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading compliance telemetry...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Safety &amp; Compliance Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time audit telemetry across autonomous voice agent transcripts
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm"
          >
            <Upload className="w-4 h-4" />
            Upload Transcripts
          </button>
          <button
            onClick={handleBatchPending}
            disabled={runningBatch || (overview?.pending_calls ?? 0) === 0}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50"
          >
            <Play className="w-4 h-4 text-emerald-500" />
            {runningBatch ? 'Evaluating...' : `Evaluate Pending (${overview?.pending_calls ?? 0})`}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {overview && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard
            title="Total Calls Processed"
            value={overview.total_calls}
            subtitle={`${overview.evaluated_calls} evaluated • ${overview.pending_calls} pending`}
            icon={<PhoneCall className="w-5 h-5 text-indigo-500" />}
          />
          <KpiCard
            title="Compliance Rate"
            value={`${overview.compliance_percentage}%`}
            subtitle={`${overview.compliant_calls} compliant • ${overview.non_compliant_calls} non-compliant`}
            icon={<CheckCircle2 className="w-5 h-5 text-emerald-500" />}
          />
          <KpiCard
            title="Critical Violations"
            value={overview.critical_violations}
            subtitle={`${overview.total_violations} total policy breaches`}
            icon={<ShieldAlert className="w-5 h-5 text-rose-500" />}
          />
          <KpiCard
            title="Pending Human Reviews"
            value={overview.pending_human_reviews}
            subtitle={`Avg Risk Score: ${overview.average_risk_score}/100`}
            icon={<ClipboardList className="w-5 h-5 text-amber-500" />}
          />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-base">Violation &amp; Compliance Trends</h2>
              <p className="text-xs text-slate-500">Daily compliant vs non-compliant call volume</p>
            </div>
            <Gauge className="w-4 h-4 text-slate-400" />
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="compliant_calls"
                  name="Compliant"
                  stroke="#10b981"
                  fill="#10b981"
                  fillOpacity={0.2}
                />
                <Area
                  type="monotone"
                  dataKey="non_compliant_calls"
                  name="Non-Compliant"
                  stroke="#f43f5e"
                  fill="#f43f5e"
                  fillOpacity={0.25}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-base">Violations by Severity</h2>
              <p className="text-xs text-slate-500">Severity impact distribution</p>
            </div>
            <AlertTriangle className="w-4 h-4 text-amber-500" />
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={violStats?.by_severity || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                <XAxis dataKey="severity" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Violations" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Highest Risk Calls Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="font-semibold text-base">Highest-Risk Audited Conversations</h2>
          <Link to="/calls" className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
            View all calls →
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Call ID</th>
                <th className="px-5 py-3">Agent</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Risk Score</th>
                <th className="px-5 py-3">Violations</th>
                <th className="px-5 py-3">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {flaggedCalls.map((c) => (
                <tr key={c.call_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-5 py-3 font-mono text-xs font-semibold">
                    <Link to={`/calls/${c.call_id}`} className="text-indigo-600 dark:text-indigo-400 hover:underline">
                      {c.call_id}
                    </Link>
                  </td>
                  <td className="px-5 py-3 text-xs font-mono">{c.agent_id}</td>
                  <td className="px-5 py-3">
                    <StatusBadge status={c.overall_status || c.evaluation_status} />
                  </td>
                  <td className="px-5 py-3">
                    <RiskScorePill score={c.risk_score} />
                  </td>
                  <td className="px-5 py-3 font-mono text-xs">{c.violation_count}</td>
                  <td className="px-5 py-3 text-xs">
                    {c.requires_human_review ? (
                      <span className="text-amber-600 dark:text-amber-400 font-medium">Required</span>
                    ) : (
                      <span className="text-slate-400">Cleared</span>
                    )}
                  </td>
                </tr>
              ))}
              {flaggedCalls.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                    No calls ingested yet. Upload transcripts to begin auditing.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <UploadModal open={uploadOpen} onClose={() => setUploadOpen(false)} onSuccess={loadData} />
    </div>
  );
}

function KpiCard({
  title,
  value,
  subtitle,
  icon,
}: {
  title: string;
  value: string | number;
  subtitle: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex items-start justify-between">
      <div className="space-y-1">
        <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{title}</div>
        <div className="text-2xl font-bold tracking-tight">{value}</div>
        <div className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</div>
      </div>
      <div className="p-2.5 rounded-lg bg-slate-100 dark:bg-slate-800">{icon}</div>
    </div>
  );
}
