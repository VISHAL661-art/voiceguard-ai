import React from 'react';

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    critical:
      'bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800',
    high: 'bg-orange-100 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800',
    medium:
      'bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    low: 'bg-sky-100 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800',
  };
  const cls = styles[severity?.toLowerCase()] || styles.low;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border uppercase tracking-wide ${cls}`}>
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const s = (status || 'pending').toLowerCase();
  const styles: Record<string, string> = {
    compliant:
      'bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800',
    completed:
      'bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800',
    non_compliant:
      'bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800',
    requires_review:
      'bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    needs_review:
      'bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    failed:
      'bg-red-200 text-red-900 border-red-300 dark:bg-red-950 dark:text-red-300 dark:border-red-800',
    pending:
      'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
  };
  const cls = styles[s] || styles.pending;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize ${cls}`}>
      {s.replace(/_/g, ' ')}
    </span>
  );
}

export function RiskScorePill({ score }: { score: number | null | undefined }) {
  if (score === null || score === undefined) {
    return <span className="text-xs text-slate-400">—</span>;
  }
  let color = 'text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/40';
  if (score >= 75) color = 'text-rose-600 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/40';
  else if (score >= 45) color = 'text-orange-600 dark:text-orange-400 bg-orange-50 dark:bg-orange-950/40';
  else if (score >= 20) color = 'text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/40';

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md font-mono text-xs font-semibold ${color}`}>
      {score}/100
    </span>
  );
}
