import React, { useEffect, useState } from 'react';
import { Edit2, Plus, Power, X } from 'lucide-react';
import { api } from '../api/client';
import type { Policy, SeverityLevel } from '../types';
import { SeverityBadge } from '../components/Badges';

export function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Policy | null>(null);

  const [policyId, setPolicyId] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('');
  const [severity, setSeverity] = useState<SeverityLevel>('high');
  const [description, setDescription] = useState('');
  const [patternsText, setPatternsText] = useState('');

  const loadPolicies = async () => {
    setLoading(true);
    try {
      const list = await api.getPolicies();
      setPolicies(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load policies');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPolicies();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setPolicyId(`POL_${String(policies.length + 1).padStart(3, '0')}`);
    setName('');
    setCategory('');
    setSeverity('high');
    setDescription('');
    setPatternsText('');
    setModalOpen(true);
  };

  const openEdit = (p: Policy) => {
    setEditing(p);
    setPolicyId(p.policy_id);
    setName(p.name);
    setCategory(p.category);
    setSeverity(p.severity);
    setDescription(p.description);
    const pats = (p.rule_definition?.prohibited_patterns as string[]) || [];
    setPatternsText(pats.join('\n'));
    setModalOpen(true);
  };

  const handleToggle = async (p: Policy) => {
    try {
      await api.updatePolicy(p.policy_id, { enabled: !p.enabled });
      await loadPolicies();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle policy');
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const prohibited_patterns = patternsText
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      if (editing) {
        await api.updatePolicy(editing.policy_id, {
          name,
          category,
          severity,
          description,
          rule_definition: {
            ...editing.rule_definition,
            prohibited_patterns,
          },
        });
      } else {
        await api.createPolicy({
          policy_id: policyId,
          name,
          category,
          severity,
          description,
          rule_definition: { prohibited_patterns },
          enabled: true,
        });
      }
      setModalOpen(false);
      await loadPolicies();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Save failed');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Policy Management Engine</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure deterministic rules, severity weights, and semantic policy definitions
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          Add Policy
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading policies...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {policies.map((p) => (
            <div
              key={p.policy_id}
              className={`bg-white dark:bg-slate-900 border rounded-xl p-5 space-y-3 transition-opacity ${
                p.enabled
                  ? 'border-slate-200 dark:border-slate-800'
                  : 'border-slate-200/60 dark:border-slate-800/60 opacity-60'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-400">
                      {p.policy_id}
                    </span>
                    <SeverityBadge severity={p.severity} />
                    <span className="text-[11px] font-mono text-slate-400">v{p.version}</span>
                  </div>
                  <h3 className="font-semibold text-base mt-1">{p.name}</h3>
                  <div className="text-xs text-slate-500">{p.category}</div>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => openEdit(p)}
                    title="Edit policy"
                    className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleToggle(p)}
                    title={p.enabled ? 'Disable policy' : 'Enable policy'}
                    className={`p-1.5 rounded-lg border ${
                      p.enabled
                        ? 'border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300'
                        : 'border-slate-300 text-slate-500 dark:border-slate-700'
                    }`}
                  >
                    <Power className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{p.description}</p>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
          <form
            onSubmit={handleSave}
            className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl max-w-lg w-full p-6 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-lg">
                {editing ? `Edit Policy ${editing.policy_id}` : 'Create Compliance Policy'}
              </h3>
              <button type="button" onClick={() => setModalOpen(false)}>
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium">Policy ID</label>
                <input
                  type="text"
                  required
                  disabled={Boolean(editing)}
                  value={policyId}
                  onChange={(e) => setPolicyId(e.target.value)}
                  className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm font-mono"
                />
              </div>
              <div>
                <label className="text-xs font-medium">Severity</label>
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
                  className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                >
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium">Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-medium">Category</label>
                <input
                  type="text"
                  required
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-medium">Description</label>
              <textarea
                rows={2}
                required
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
              />
            </div>

            <div>
              <label className="text-xs font-medium">Deterministic Regex Patterns (one per line)</label>
              <textarea
                rows={3}
                value={patternsText}
                onChange={(e) => setPatternsText(e.target.value)}
                className="mt-1 w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs font-mono"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="px-4 py-2 rounded-lg text-sm border border-slate-300 dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700"
              >
                Save Policy
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
