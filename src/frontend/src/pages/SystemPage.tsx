import React, { useEffect, useState } from 'react';
import { Activity, Cpu, Database, Play, RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';
import type { SystemStatus } from '../types';

export function SystemPage() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [batchMsg, setBatchMsg] = useState<string | null>(null);
  const [runningBatch, setRunningBatch] = useState(false);

  const loadStatus = async () => {
    setLoading(true);
    try {
      const res = await api.getSystemStatus();
      setStatus(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const triggerBatch = async () => {
    setRunningBatch(true);
    setBatchMsg(null);
    try {
      const res = await api.runBatchEvaluation({ only_pending: true, batch_size: status?.batch_size || 50 });
      setBatchMsg(
        `Batch complete: ${res.evaluated_count} evaluated, ${res.skipped_duplicates} skipped, ${res.failed_count} failed in ${res.duration_ms} ms.`
      );
      await loadStatus();
    } catch (err) {
      setBatchMsg(err instanceof Error ? err.message : 'Batch execution error');
    } finally {
      setRunningBatch(false);
    }
  };

  if (loading && !status) {
    return <div className="py-16 text-center text-sm text-slate-500">Checking system health...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">System Monitoring &amp; Batch Health</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Pipeline telemetry, database connectivity, latency SLA, and AI provider mode
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={loadStatus}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm border border-slate-300 dark:border-slate-700"
          >
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
          <button
            onClick={triggerBatch}
            disabled={runningBatch}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {runningBatch ? 'Running Batch...' : 'Run Pending Batch'}
          </button>
        </div>
      </div>

      {batchMsg && (
        <div className="p-3 rounded-lg bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-sm">
          {batchMsg}
        </div>
      )}

      {status && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <InfoTile
            icon={<Activity className="w-5 h-5 text-emerald-500" />}
            label="System Health"
            value={status.status.toUpperCase()}
            sub={`Uptime: ${status.uptime_seconds}s • v${status.version}`}
          />
          <InfoTile
            icon={<Database className="w-5 h-5 text-indigo-500" />}
            label="Database Status"
            value={status.database_connected ? 'CONNECTED' : 'DISCONNECTED'}
            sub={`Active Policies: ${status.active_policies}`}
          />
          <InfoTile
            icon={<Cpu className="w-5 h-5 text-amber-500" />}
            label="AI Evaluation Provider"
            value={status.evaluation_mode}
            sub={
              status.gemini_configured
                ? `Gemini Active (${status.gemini_model})`
                : 'Mock / Deterministic Mode (No API Key)'
            }
          />
          <InfoTile
            icon={<ShieldCheck className="w-5 h-5 text-sky-500" />}
            label="Calls & Evaluations"
            value={`${status.total_evaluations} / ${status.total_calls}`}
            sub={`Pending queue: ${status.pending_calls} • Failures: ${status.failed_evaluations}`}
          />
          <InfoTile
            icon={<Activity className="w-5 h-5 text-violet-500" />}
            label="Average Evaluation Latency"
            value={`${status.average_latency_ms} ms`}
            sub="End-to-end 3-layer hybrid evaluation"
          />
          <InfoTile
            icon={<Cpu className="w-5 h-5 text-slate-500" />}
            label="Batch Worker Config"
            value={`Size ${status.batch_size}`}
            sub={`Max bounded concurrency: ${status.max_concurrency} workers`}
          />
        </div>
      )}
    </div>
  );
}

function InfoTile({
  icon,
  label,
  value,
  sub,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub: string;
}) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        {icon}
      </div>
      <div className="text-xl font-bold font-mono">{value}</div>
      <div className="text-xs text-slate-500">{sub}</div>
    </div>
  );
}
