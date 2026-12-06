import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Play, Search, Upload } from 'lucide-react';
import { api } from '../api/client';
import type { PaginatedCalls } from '../types';
import { RiskScorePill, StatusBadge } from '../components/Badges';
import { UploadModal } from '../components/UploadModal';

export function CallsPage() {
  const [data, setData] = useState<PaginatedCalls | null>(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [riskCategory, setRiskCategory] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [evaluatingId, setEvaluatingId] = useState<string | null>(null);

  const loadCalls = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getCalls({
        page,
        page_size: 15,
        search: search.trim() || undefined,
        status: status || undefined,
        risk_category: riskCategory || undefined,
        sort_by: 'call_timestamp',
        sort_order: 'desc',
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load calls');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCalls();
  }, [page, status, riskCategory]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    loadCalls();
  };

  const handleEvaluate = async (callId: string) => {
    setEvaluatingId(callId);
    try {
      await api.runEvaluation(callId, false);
      await loadCalls();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed');
    } finally {
      setEvaluatingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Call Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search, filter, ingest, and audit voice-agent conversation records
          </p>
        </div>
        <button
          onClick={() => setUploadOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700"
        >
          <Upload className="w-4 h-4" />
          Upload CSV / JSON
        </button>
      </div>

      {/* Filters */}
      <form
        onSubmit={handleSearchSubmit}
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex flex-wrap gap-3 items-center"
      >
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search call ID, agent ID, customer ID, or transcript text..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
          />
        </div>
        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="compliant">Compliant</option>
          <option value="non_compliant">Non-Compliant</option>
          <option value="requires_review">Requires Review</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
        </select>
        <select
          value={riskCategory}
          onChange={(e) => {
            setRiskCategory(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
        >
          <option value="">All Risk Levels</option>
          <option value="critical">Critical (75-100)</option>
          <option value="high">High (45-74)</option>
          <option value="moderate">Moderate (20-44)</option>
          <option value="low">Low (0-19)</option>
        </select>
        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900 text-sm font-medium"
        >
          Search
        </button>
      </form>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Call ID</th>
                <th className="px-5 py-3">Agent ID</th>
                <th className="px-5 py-3">Timestamp</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Risk Score</th>
                <th className="px-5 py-3">Violations</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-slate-500">
                    Loading calls...
                  </td>
                </tr>
              ) : (data?.items || []).length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-slate-500">
                    No matching calls found.
                  </td>
                </tr>
              ) : (
                data?.items.map((c) => (
                  <tr key={c.call_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-5 py-3 font-mono text-xs font-semibold">
                      <Link
                        to={`/calls/${c.call_id}`}
                        className="text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        {c.call_id}
                      </Link>
                    </td>
                    <td className="px-5 py-3 font-mono text-xs">{c.agent_id}</td>
                    <td className="px-5 py-3 text-xs text-slate-500">
                      {new Date(c.call_timestamp).toLocaleString()}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={c.overall_status || c.evaluation_status} />
                    </td>
                    <td className="px-5 py-3">
                      <RiskScorePill score={c.risk_score} />
                    </td>
                    <td className="px-5 py-3 font-mono text-xs">{c.violation_count}</td>
                    <td className="px-5 py-3 text-right space-x-2">
                      {c.evaluation_status === 'pending' && (
                        <button
                          onClick={() => handleEvaluate(c.call_id)}
                          disabled={evaluatingId === c.call_id}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 text-xs font-medium"
                        >
                          <Play className="w-3 h-3" />
                          {evaluatingId === c.call_id ? 'Running...' : 'Audit'}
                        </button>
                      )}
                      <Link
                        to={`/calls/${c.call_id}`}
                        className="text-xs font-medium text-slate-600 dark:text-slate-300 hover:text-indigo-500"
                      >
                        Inspect →
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && (
          <div className="px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
            <div>
              Showing page {data.page} of {data.total_pages} ({data.total} total calls)
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="p-1.5 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                disabled={page >= data.total_pages}
                className="p-1.5 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>

      <UploadModal open={uploadOpen} onClose={() => setUploadOpen(false)} onSuccess={loadCalls} />
    </div>
  );
}
