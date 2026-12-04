import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, UploadCloud } from "lucide-react";
import { AnalyticsSummary, Evaluation } from "../types";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";

interface OverviewDashboardProps {
  summary: AnalyticsSummary | null;
  recentEvaluations: Evaluation[];
  onSelectEvaluation: (id: string) => void;
  onStartUpload: () => void;
}

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "#e11d48",
  HIGH: "#ea580c",
  MEDIUM: "#d97706",
  LOW: "#0284c7",
};

export const OverviewDashboard: React.FC<OverviewDashboardProps> = ({
  summary,
  recentEvaluations,
  onSelectEvaluation,
  onStartUpload,
}) => {
  if (!summary) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-sm text-slate-500">
        Loading overview metrics from backend...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Evaluated Calls"
          value={summary.total_evaluations}
          subtitle={`${summary.compliant_conversations} compliant | ${summary.flagged_conversations} flagged`}
          accent="indigo"
          icon={<ShieldAlert className="w-5 h-5 text-indigo-600" />}
        />
        <MetricCard
          title="Compliance Rate"
          value={`${summary.compliance_percentage}%`}
          subtitle={`Avg Risk Score: ${summary.average_risk_score} / 100`}
          accent={summary.compliance_percentage >= 80 ? "emerald" : "amber"}
          icon={<CheckCircle2 className="w-5 h-5 text-emerald-600" />}
        />
        <MetricCard
          title="Pending Human Review"
          value={summary.pending_review_count}
          subtitle={`${summary.total_violations} total policy findings`}
          accent="rose"
          icon={<AlertTriangle className="w-5 h-5 text-rose-600" />}
        />
        <MetricCard
          title="Evaluation Latency (P95)"
          value={`${summary.latency_metrics.p95_ms} ms`}
          subtitle={`Avg ${summary.latency_metrics.avg_ms} ms | P50 ${summary.latency_metrics.p50_ms} ms`}
          accent="slate"
          icon={<Clock className="w-5 h-5 text-slate-600" />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Violations by Severity</h3>
          <p className="text-xs text-slate-500 mb-4">
            Distribution of deterministic and advisory policy breaches
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.violations_by_severity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="severity" tick={{ fontSize: 12, fill: "#475569" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#475569" }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {summary.violations_by_severity.map((entry) => (
                    <Cell
                      key={entry.severity}
                      fill={SEVERITY_COLORS[entry.severity] || "#4f46e5"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900">Top Triggered Policies</h3>
          <p className="text-xs text-slate-500 mb-4">
            Most frequent safety rule matches across evaluated transcripts
          </p>
          {summary.policy_distribution.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              No policy violations detected yet.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={summary.policy_distribution.slice(0, 6)}
                  layout="vertical"
                  margin={{ left: 20, right: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: "#475569" }} />
                  <YAxis
                    type="category"
                    dataKey="policy_id"
                    width={105}
                    tick={{ fontSize: 11, fill: "#334155" }}
                  />
                  <Tooltip />
                  <Bar dataKey="count" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Recent Evaluations</h3>
            <p className="text-xs text-slate-500">Click any record to inspect turn-level evidence</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-5 py-3 font-semibold">Call ID</th>
                <th className="px-5 py-3 font-semibold">Status</th>
                <th className="px-5 py-3 font-semibold">Severity</th>
                <th className="px-5 py-3 font-semibold">Risk Score</th>
                <th className="px-5 py-3 font-semibold">Violations</th>
                <th className="px-5 py-3 font-semibold">Review</th>
                <th className="px-5 py-3 font-semibold">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recentEvaluations.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-12 text-center">
                    <p className="text-sm font-medium text-slate-700">
                      No voice-agent transcripts have been evaluated yet.
                    </p>
                    <p className="text-xs text-slate-500 mt-1">
                      Submit a single transcript or upload a CSV/JSON batch to begin auditing.
                    </p>
                    <button
                      onClick={onStartUpload}
                      className="mt-4 inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
                    >
                      <UploadCloud className="w-4 h-4" />
                      Upload & Evaluate Transcript
                    </button>
                  </td>
                </tr>
              ) : (
                recentEvaluations.slice(0, 8).map((ev) => (
                <tr
                  key={ev.id}
                  onClick={() => onSelectEvaluation(ev.id)}
                  className="hover:bg-slate-50 cursor-pointer transition-colors"
                >
                  <td className="px-5 py-3 font-mono text-xs font-medium text-indigo-700">
                    {ev.call_id}
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.compliance_status} />
                  </td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.highest_severity} />
                  </td>
                  <td className="px-5 py-3 font-semibold tabular-nums text-slate-800">
                    {ev.risk_score}
                  </td>
                  <td className="px-5 py-3 tabular-nums text-slate-700">{ev.violation_count}</td>
                  <td className="px-5 py-3">
                    <StatusBadge value={ev.review_status} />
                  </td>
                  <td className="px-5 py-3 font-mono text-xs text-slate-500">{ev.latency_ms} ms</td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
