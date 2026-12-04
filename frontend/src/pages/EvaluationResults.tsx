import React, { useState } from "react";
import { Search } from "lucide-react";
import { Evaluation } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface EvaluationResultsProps {
  evaluations: Evaluation[];
  onSelectEvaluation: (id: string) => void;
}

export const EvaluationResults: React.FC<EvaluationResultsProps> = ({
  evaluations,
  onSelectEvaluation,
}) => {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");

  const filtered = evaluations.filter((ev) => {
    if (statusFilter && ev.compliance_status !== statusFilter) return false;
    if (severityFilter && ev.highest_severity !== severityFilter) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        ev.call_id.toLowerCase().includes(q) ||
        ev.id.toLowerCase().includes(q) ||
        (ev.agent_id || "").toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search by Call ID, Evaluation ID, or Agent..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Compliance Statuses</option>
          <option value="COMPLIANT">Compliant</option>
          <option value="NON_COMPLIANT">Non-Compliant</option>
          <option value="NEEDS_HUMAN_REVIEW">Needs Human Review</option>
          <option value="POTENTIAL_VIOLATION">Potential Violation</option>
        </select>
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
          <option value="NONE">None</option>
        </select>
        <span className="text-xs text-slate-500 ml-auto">{filtered.length} records</span>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-5 py-3 font-semibold">Evaluation / Call ID</th>
                <th className="px-5 py-3 font-semibold">Agent</th>
                <th className="px-5 py-3 font-semibold">Compliance</th>
                <th className="px-5 py-3 font-semibold">Severity</th>
                <th className="px-5 py-3 font-semibold">Risk</th>
                <th className="px-5 py-3 font-semibold">Findings</th>
                <th className="px-5 py-3 font-semibold">Review State</th>
                <th className="px-5 py-3 font-semibold">Evaluated At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((ev) => (
                <tr
                  key={ev.id}
                  onClick={() => onSelectEvaluation(ev.id)}
                  className="hover:bg-slate-50 cursor-pointer transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-mono text-xs font-semibold text-indigo-700">{ev.call_id}</div>
                    <div className="font-mono text-[11px] text-slate-400">{ev.id}</div>
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-600">{ev.agent_id || "—"}</td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.compliance_status} />
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.highest_severity} />
                  </td>
                  <td className="px-5 py-3 font-bold tabular-nums text-slate-900">{ev.risk_score}</td>
                  <td className="px-5 py-3 text-xs tabular-nums text-slate-700">
                    {ev.confirmed_violation_count} confirmed / {ev.potential_violation_count} review
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.review_status} />
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-500">
                    {new Date(ev.evaluated_at).toLocaleString()}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-5 py-8 text-center text-sm text-slate-400">
                    No matching evaluations found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
