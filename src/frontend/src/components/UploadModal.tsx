import React, { useState } from 'react';
import { Upload, X, Play } from 'lucide-react';
import { api } from '../api/client';
import type { CallUploadResponse } from '../types';

export function UploadModal({
  open,
  onClose,
  onSuccess,
}: {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [jsonText, setJsonText] = useState('');
  const [autoEvaluate, setAutoEvaluate] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CallUploadResponse | null>(null);

  if (!open) return null;

  const handleUpload = async () => {
    setError(null);
    setResult(null);
    setLoading(true);
    try {
      let res: CallUploadResponse;
      if (file) {
        res = await api.uploadCallsFile(file);
      } else if (jsonText.trim()) {
        res = await api.uploadCallsJson(jsonText.trim());
      } else {
        throw new Error('Select a CSV/JSON file or paste JSON transcript payload.');
      }
      setResult(res);
      if (autoEvaluate && res.ingested_call_ids.length > 0) {
        await api.runBatchEvaluation({ call_ids: res.ingested_call_ids });
      }
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl max-w-xl w-full p-6 shadow-2xl space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold">Upload Voice Transcripts (CSV / JSON)</h3>
          <button onClick={onClose} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="space-y-3">
          <label className="block border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-lg p-5 text-center cursor-pointer hover:border-indigo-500 transition-colors">
            <Upload className="w-6 h-6 mx-auto mb-2 text-indigo-500" />
            <div className="text-sm font-medium">
              {file ? file.name : 'Click to choose a .csv or .json transcript file'}
            </div>
            <div className="text-xs text-slate-500 mt-1">Max 10 MB • UTF-8 encoded</div>
            <input
              type="file"
              accept=".csv,.json"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>

          <div className="text-xs text-center text-slate-400 uppercase tracking-wider">or paste JSON</div>

          <textarea
            rows={5}
            value={jsonText}
            onChange={(e) => setJsonText(e.target.value)}
            placeholder='{"calls": [{"call_id": "CALL_DEMO_1", "agent_id": "AGT_001", "customer_id": "CUST_901", "timestamp": "2026-12-01T10:00:00Z", "transcript": "Agent: Your loan is 100% guaranteed approval."}]}'
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 p-3 text-xs font-mono"
          />

          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={autoEvaluate}
              onChange={(e) => setAutoEvaluate(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Immediately run hybrid safety evaluation on ingested calls
          </label>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {result && (
          <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs space-y-1">
            <div className="font-semibold text-emerald-700 dark:text-emerald-300">
              Ingestion Complete
            </div>
            <div>
              Ingested: {result.ingested_count} • Duplicates Skipped: {result.duplicate_count} • Rejected: {result.rejected_count}
            </div>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-sm font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Close
          </button>
          <button
            onClick={handleUpload}
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {loading ? 'Processing...' : 'Upload & Process'}
          </button>
        </div>
      </div>
    </div>
  );
}
