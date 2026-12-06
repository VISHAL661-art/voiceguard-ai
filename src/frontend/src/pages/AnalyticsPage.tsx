import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import type { AgentStat, TrendPoint, ViolationAnalytics } from '../types';

const PIE_COLORS = ['#f43f5e', '#f97316', '#f59e0b', '#0ea5e9'];

export function AnalyticsPage() {
  const [violAnalytics, setViolAnalytics] = useState<ViolationAnalytics | null>(null);
  const [agents, setAgents] = useState<AgentStat[]>([]);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getViolationAnalytics(), api.getAgentAnalytics(), api.getTrends()])
      .then(([va, ag, tr]) => {
        setViolAnalytics(va);
        setAgents(ag);
        setTrends(tr);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load analytics'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="py-16 text-center text-sm text-slate-500">Computing violation analytics...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Violation Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Category breakdowns, agent risk profiles, score distributions, and compliance trends
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 text-sm text-rose-600">{error}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Violations by Category */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <h2 className="font-semibold text-base mb-4">Violations by Category</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={violAnalytics?.by_category || []} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="category" type="category" width={150} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Violations" fill="#6366f1" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Violations by Severity */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <h2 className="font-semibold text-base mb-4">Violations by Severity</h2>
          <div className="h-72 flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={violAnalytics?.by_severity || []}
                  dataKey="count"
                  nameKey="severity"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={95}
                  label={({ severity, count }) => `${severity}: ${count}`}
                >
                  {(violAnalytics?.by_severity || []).map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Risk Score Distribution */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <h2 className="font-semibold text-base mb-4">Risk Score Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={violAnalytics?.risk_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Calls" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Average Risk Score Trend */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <h2 className="font-semibold text-base mb-4">Average Risk Score &amp; Violation Trend</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="average_risk_score"
                  name="Avg Risk Score"
                  stroke="#f59e0b"
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="violation_count"
                  name="Violations"
                  stroke="#f43f5e"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Agent-wise Violation Distribution */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="font-semibold text-base">Agent-wise Violation Distribution</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Agent ID</th>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Total Calls</th>
                <th className="px-5 py-3">Non-Compliant</th>
                <th className="px-5 py-3">Total Violations</th>
                <th className="px-5 py-3">Critical</th>
                <th className="px-5 py-3">Avg Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {agents.map((ag) => (
                <tr key={ag.agent_id}>
                  <td className="px-5 py-3 font-mono text-xs font-semibold">{ag.agent_id}</td>
                  <td className="px-5 py-3">{ag.agent_name}</td>
                  <td className="px-5 py-3 font-mono text-xs">{ag.total_calls}</td>
                  <td className="px-5 py-3 font-mono text-xs">{ag.non_compliant_calls}</td>
                  <td className="px-5 py-3 font-mono text-xs">{ag.total_violations}</td>
                  <td className="px-5 py-3 font-mono text-xs text-rose-500 font-semibold">
                    {ag.critical_violations}
                  </td>
                  <td className="px-5 py-3 font-mono text-xs">{ag.average_risk_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
