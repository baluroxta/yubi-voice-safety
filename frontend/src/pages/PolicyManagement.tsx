import React, { useState } from "react";
import { Plus, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { Policy } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface PolicyManagementProps {
  policies: Policy[];
  onRefresh: () => void;
}

export const PolicyManagement: React.FC<PolicyManagementProps> = ({ policies, onRefresh }) => {
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("misleading_claim");
  const [severity, setSeverity] = useState("HIGH");
  const [description, setDescription] = useState("");
  const [keywordsText, setKeywordsText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleToggle = async (policy: Policy) => {
    setBusyId(policy.id);
    setError(null);
    try {
      await api.updatePolicy(policy.id, { enabled: !policy.enabled });
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update policy");
    } finally {
      setBusyId(null);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const keywords = keywordsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (keywords.length === 0) {
      setError("Provide at least one detection keyword or phrase.");
      return;
    }
    try {
      await api.createPolicy({
        name,
        category,
        severity,
        description,
        detection_conditions: {
          rule_type: "contextual_pattern",
          target_speaker: "agent",
          finding_type: "CONFIRMED_VIOLATION",
          keywords,
          negation_window_chars: 40,
          negation_terms: ["cannot", "do not", "never", "not"],
          explanation: description,
        },
        enabled: true,
      });
      setName("");
      setDescription("");
      setKeywordsText("");
      setShowCreate(false);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create policy");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Active Safety Policy Registry</h3>
          <p className="text-xs text-slate-500">
            Configure deterministic invariant rules, severity tiers, and custom keyword/regex detections
          </p>
        </div>
        <button
          onClick={() => setShowCreate((s) => !s)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
        >
          <Plus className="w-4 h-4" />
          New Custom Policy
        </button>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 text-sm text-rose-800">
          {error}
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <h4 className="text-sm font-semibold text-slate-900">Create Custom Safety Policy</h4>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Policy Name *</label>
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Unapproved Crypto Yield Pitch"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="financial_promise">Financial Promise</option>
                <option value="misleading_claim">Misleading Claim</option>
                <option value="privacy_pii">Privacy / PII</option>
                <option value="confidential_disclosure">Confidential Disclosure</option>
                <option value="abusive_language">Abusive Language</option>
                <option value="policy_bypass">Policy Bypass</option>
                <option value="contradiction_harm">Contradiction / Harm</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Severity</label>
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Description *</label>
            <textarea
              required
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain what this rule prevents..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Trigger Keywords / Phrases (comma-separated) *
            </label>
            <input
              required
              value={keywordsText}
              onChange={(e) => setKeywordsText(e.target.value)}
              placeholder="crypto guaranteed, insider tip, off-the-record discount"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
            >
              Save Policy
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {policies.map((pol) => (
          <div
            key={pol.id}
            className={`bg-white rounded-xl border p-5 shadow-sm flex flex-col justify-between gap-4 ${
              pol.enabled ? "border-slate-200" : "border-slate-200 opacity-70"
            }`}
          >
            <div className="space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-indigo-600 shrink-0" />
                  <span className="font-mono text-xs font-semibold text-indigo-700">{pol.id}</span>
                  <span className="text-[11px] text-slate-400">v{pol.version}</span>
                </div>
                <StatusBadge value={pol.severity} />
              </div>
              <h4 className="text-sm font-semibold text-slate-900">{pol.name}</h4>
              <p className="text-xs text-slate-600 leading-relaxed">{pol.description}</p>
            </div>

            <div className="flex items-center justify-between pt-3 border-t border-slate-100 text-xs">
              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-mono">
                {pol.category}
              </span>
              <button
                disabled={busyId === pol.id}
                onClick={() => handleToggle(pol)}
                className={`px-3 py-1 rounded-md font-medium transition-colors ${
                  pol.enabled
                    ? "bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100"
                    : "bg-slate-100 text-slate-600 border border-slate-300 hover:bg-slate-200"
                }`}
              >
                {pol.enabled ? "Enabled" : "Disabled"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
