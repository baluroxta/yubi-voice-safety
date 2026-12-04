import React, { useState } from "react";
import { ShieldCheck, ShieldAlert } from "lucide-react";
import { AuditLog, AuditVerifyResult } from "../types";

interface AuditLogsProps {
  logs: AuditLog[];
  chainStatus: AuditVerifyResult | null;
  onVerifyChain: () => void;
}

export const AuditLogs: React.FC<AuditLogsProps> = ({ logs, chainStatus, onVerifyChain }) => {
  const [eventFilter, setEventFilter] = useState("");

  const filtered = logs.filter((l) => !eventFilter || l.event_type === eventFilter);
  const eventTypes = Array.from(new Set(logs.map((l) => l.event_type)));

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          {chainStatus?.valid ? (
            <ShieldCheck className="w-5 h-5 text-emerald-600" />
          ) : (
            <ShieldAlert className="w-5 h-5 text-rose-600" />
          )}
          <div>
            <p className="text-sm font-semibold text-slate-900">
              SHA-256 Append-Only Audit Chain:{" "}
              <span className={chainStatus?.valid ? "text-emerald-700" : "text-rose-700"}>
                {chainStatus ? (chainStatus.valid ? "VERIFIED INTACT" : "TAMPER DETECTED") : "Checking..."}
              </span>
            </p>
            <p className="text-xs text-slate-500 font-mono">
              Records: {chainStatus?.total_records ?? logs.length} | Head Hash:{" "}
              {chainStatus?.head_hash?.slice(0, 18) || "—"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={eventFilter}
            onChange={(e) => setEventFilter(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="">All Event Types</option>
            {eventTypes.map((et) => (
              <option key={et} value={et}>
                {et}
              </option>
            ))}
          </select>
          <button
            onClick={onVerifyChain}
            className="px-3 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
          >
            Re-Verify Integrity
          </button>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">#</th>
                <th className="px-4 py-3 font-semibold">Timestamp</th>
                <th className="px-4 py-3 font-semibold">Event Type</th>
                <th className="px-4 py-3 font-semibold">Actor</th>
                <th className="px-4 py-3 font-semibold">Entity</th>
                <th className="px-4 py-3 font-semibold">Details</th>
                <th className="px-4 py-3 font-semibold">Entry Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-400">
                    No audit events recorded yet. Events appear automatically as transcripts, policies, or reviews are processed.
                  </td>
                </tr>
              ) : (
                filtered.map((log) => (
                <tr key={log.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-mono text-slate-500">{log.id}</td>
                  <td className="px-4 py-2.5 text-slate-600 whitespace-nowrap">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-mono font-semibold text-indigo-700">
                    {log.event_type}
                  </td>
                  <td className="px-4 py-2.5 text-slate-700">{log.actor}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-700">
                    {log.entity_type}:{log.entity_id}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600 max-w-md truncate">
                    {JSON.stringify(log.details_json)}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-400">
                    {log.entry_hash.slice(0, 12)}…
                  </td>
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
