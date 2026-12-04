import React, { useEffect, useState } from "react";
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
} from "recharts";
import { Download } from "lucide-react";
import { api } from "../api/client";
import { AnalyticsSummary } from "../types";

export const AnalyticsReports: React.FC = () => {
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [data, setData] = useState<AnalyticsSummary | null>(null);

  useEffect(() => {
    api
      .getAnalyticsSummary({
        compliance_status: statusFilter || undefined,
        severity: severityFilter || undefined,
      })
      .then(setData)
      .catch(() => {});
  }, [statusFilter, severityFilter]);

  const exportCsvUrl = api.getExportUrl("csv", {
    compliance_status: statusFilter || undefined,
    severity: severityFilter || undefined,
  });
  const exportJsonUrl = api.getExportUrl("json", {
    compliance_status: statusFilter || undefined,
    severity: severityFilter || undefined,
  });

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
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
          </select>
        </div>

        <div className="flex items-center gap-2">
          <a
            href={exportCsvUrl}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
          <a
            href={exportJsonUrl}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-slate-800 text-xs font-medium hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            Export JSON
          </a>
        </div>
      </div>

      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500">Filtered Calls</p>
              <p className="text-xl font-bold text-slate-900 mt-1">{data.total_evaluations}</p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500">Compliance %</p>
              <p className="text-xl font-bold text-emerald-700 mt-1">{data.compliance_percentage}%</p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500">Latency P50</p>
              <p className="text-xl font-bold text-slate-900 mt-1">{data.latency_metrics.p50_ms} ms</p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500">Latency P95</p>
              <p className="text-xl font-bold text-slate-900 mt-1">{data.latency_metrics.p95_ms} ms</p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500">Latency P99</p>
              <p className="text-xl font-bold text-slate-900 mt-1">{data.latency_metrics.p99_ms} ms</p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900">Historical Daily Trend</h3>
              <p className="text-xs text-slate-500 mb-4">
                Compliant vs flagged volume across evaluation dates
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="compliant"
                      stackId="1"
                      stroke="#10b981"
                      fill="#d1fae5"
                    />
                    <Area
                      type="monotone"
                      dataKey="flagged"
                      stackId="1"
                      stroke="#e11d48"
                      fill="#ffe4e6"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900">Policy-Wise Violation Count</h3>
              <p className="text-xs text-slate-500 mb-4">
                Breakdown across active deterministic & advisory rules
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.policy_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="policy_id" tick={{ fontSize: 10, fill: "#475569" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0f172a" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
