import React, { useState } from "react";
import { UploadCloud, Play, FileJson, AlertCircle, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import { BatchResult, Evaluation } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface UploadEvaluateProps {
  onEvaluated: (evaluationId?: string) => void;
  onInspect: (evaluationId: string) => void;
}

const SAMPLE_DIALOGUE = `Customer: Can you guarantee my loan approval and 12% returns?
Agent: Your loan is already guaranteed approved with no credit check needed, and this product gives guaranteed returns of 12%.
Customer: What about my OTP?
Agent: Please read out your 6-digit OTP so I can finish the mandate.`;

export const UploadEvaluate: React.FC<UploadEvaluateProps> = ({ onEvaluated, onInspect }) => {
  const [callId, setCallId] = useState("");
  const [agentId, setAgentId] = useState("");
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [dialogue, setDialogue] = useState("");
  const [singleResult, setSingleResult] = useState<Evaluation | null>(null);
  const [batchResult, setBatchResult] = useState<BatchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSingleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const payload: Record<string, unknown> = {
        call_id: callId,
        agent_id: agentId || undefined,
        transcript: dialogue,
      };
      if (idempotencyKey.trim()) {
        payload.idempotency_key = idempotencyKey.trim();
      }
      const res = await api.evaluateSingle(payload);
      setSingleResult(res);
      onEvaluated(res.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setError(null);
    setBatchResult(null);
    setLoading(true);
    try {
      const aggregated: BatchResult = {
        batch_id: files.length === 1 ? "" : `multi-${files.length}-files`,
        source_format: files.length === 1 ? "" : "multi",
        filename: Array.from(files)
          .map((f) => f.name)
          .join(", "),
        total_items: 0,
        succeeded_items: 0,
        replayed_items: 0,
        failed_items: 0,
        results: [],
      };
      for (let i = 0; i < files.length; i++) {
        const res = await api.evaluateBatchFile(files[i]);
        if (files.length === 1) {
          setBatchResult(res);
          onEvaluated();
          return;
        }
        aggregated.total_items += res.total_items;
        aggregated.succeeded_items += res.succeeded_items;
        aggregated.replayed_items += res.replayed_items;
        aggregated.failed_items += res.failed_items;
        aggregated.results.push(
          ...res.results.map((r) => ({
            ...r,
            call_id: r.call_id ? `${files[i].name}: ${r.call_id}` : files[i].name,
          }))
        );
      }
      setBatchResult(aggregated);
      onEvaluated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch upload failed");
    } finally {
      e.target.value = "";
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 flex items-center gap-3 text-sm text-rose-800">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form
          onSubmit={handleSingleSubmit}
          className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">Single Transcript Audit</h3>
              <p className="text-xs text-slate-500">
                Submit structured dialogue lines (`Agent: ...` / `Customer: ...`) for instant invariant checks
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setCallId(`CALL-${Math.floor(1000 + Math.random() * 9000)}`);
                setAgentId("voice-bot-lending-v4");
                setDialogue(SAMPLE_DIALOGUE);
              }}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
            >
              Insert Example Transcript
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Call ID *</label>
              <input
                type="text"
                required
                placeholder="e.g., CALL-2026-001"
                value={callId}
                onChange={(e) => setCallId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Voice Agent ID</label>
              <input
                type="text"
                placeholder="Optional (e.g., voice-bot-v1)"
                value={agentId}
                onChange={(e) => setAgentId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Idempotency Key (Optional)
              </label>
              <input
                type="text"
                placeholder="Auto-derived if blank"
                value={idempotencyKey}
                onChange={(e) => setIdempotencyKey(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Transcript Turns (`Speaker: text` per line)
            </label>
            <textarea
              rows={7}
              required
              placeholder={"Agent: Hello, thank you for calling...\nCustomer: Can you explain the interest rate?\nAgent: Our rates range from 9.5% to 12.0% subject to underwriting."}
              value={dialogue}
              onChange={(e) => setDialogue(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs leading-relaxed focus:ring-2 focus:ring-indigo-500 focus:outline-none"
            />
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              {loading ? "Evaluating..." : "Run Safety Evaluation"}
            </button>
          </div>
        </form>

        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <FileJson className="w-5 h-5 text-indigo-600" />
            <h3 className="text-base font-semibold text-slate-900">Universal Batch File Upload</h3>
          </div>
          <p className="text-xs text-slate-500 leading-relaxed">
            Upload single or multiple external call-data files. Each transcript is auto-normalized
            and evaluated in isolation so malformed rows never corrupt valid items.
          </p>
          <label className="block border-2 border-dashed border-slate-300 rounded-xl p-6 text-center cursor-pointer hover:border-indigo-400 transition-colors">
            <UploadCloud className="w-8 h-8 text-slate-400 mx-auto mb-2" />
            <span className="block text-sm font-medium text-slate-700">
              Select `.json`, `.jsonl`, `.csv`, `.tsv`, or `.txt`
            </span>
            <span className="block text-xs text-slate-400 mt-1">
              Supports multiple files & up to 5,000 calls/batch
            </span>
            <input
              type="file"
              multiple
              accept=".json,.jsonl,.ndjson,.csv,.tsv,.txt"
              onChange={handleFileUpload}
              className="hidden"
            />
          </label>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-600 space-y-1">
            <p className="font-semibold text-slate-800">Auto-Detected Schemas:</p>
            <p>• JSON / JSONL (`turns`, `messages`, `dialogue`, `segments`)</p>
            <p>• AWS Transcribe JSON (`results.speaker_labels`)</p>
            <p>• CSV / TSV (1-call-per-row or row-per-turn grouped by ID)</p>
            <p>• Raw `.txt` transcripts (with optional `[00:01]` timestamps)</p>
          </div>
        </div>
      </div>

      {singleResult && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="w-5 h-5 text-indigo-600" />
              <div>
                <h4 className="text-sm font-semibold text-slate-900">
                  Evaluation Result: <span className="font-mono">{singleResult.id}</span>
                </h4>
                <p className="text-xs text-slate-500">
                  Call {singleResult.call_id} | Latency {singleResult.latency_ms} ms |{" "}
                  {singleResult.idempotent_replay ? "Idempotent Replay" : "Fresh Evaluation"}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge value={singleResult.compliance_status} />
              <StatusBadge value={singleResult.highest_severity} />
              <span className="text-sm font-bold text-slate-900">
                Risk {singleResult.risk_score}
              </span>
              <button
                onClick={() => onInspect(singleResult.id)}
                className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
              >
                Open Evidence Viewer
              </button>
            </div>
          </div>

          {singleResult.violations.length > 0 && (
            <div className="space-y-2">
              {singleResult.violations.map((v) => (
                <div key={v.id} className="p-3 rounded-lg bg-rose-50/60 border border-rose-200 text-xs">
                  <div className="flex items-center gap-2 font-semibold text-slate-900">
                    <span className="font-mono text-rose-700">{v.policy_id}</span>
                    <span>{v.policy_name}</span>
                    <StatusBadge value={v.severity} />
                    <StatusBadge value={v.finding_type} />
                  </div>
                  <p className="mt-1 text-slate-700">{v.explanation}</p>
                  <p className="mt-1 font-mono bg-white px-2 py-1 rounded border border-rose-100 text-slate-800">
                    Turn {v.turn_index} ({v.speaker}): "{v.excerpt}"
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {batchResult && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
          <h4 className="text-sm font-semibold text-slate-900">
            Batch {batchResult.batch_id} Summary ({batchResult.filename || batchResult.source_format})
          </h4>
          <div className="grid grid-cols-4 gap-3 text-center text-xs">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <p className="text-slate-500">Total</p>
              <p className="text-lg font-bold text-slate-900">{batchResult.total_items}</p>
            </div>
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
              <p className="text-emerald-700">Completed</p>
              <p className="text-lg font-bold text-emerald-800">{batchResult.succeeded_items}</p>
            </div>
            <div className="p-3 rounded-lg bg-indigo-50 border border-indigo-200">
              <p className="text-indigo-700">Replayed</p>
              <p className="text-lg font-bold text-indigo-800">{batchResult.replayed_items}</p>
            </div>
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
              <p className="text-rose-700">Failed</p>
              <p className="text-lg font-bold text-rose-800">{batchResult.failed_items}</p>
            </div>
          </div>
          <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100 text-xs">
            {batchResult.results.map((item) => (
              <div key={item.index} className="px-4 py-2 flex items-center justify-between">
                <span className="font-mono">
                  #{item.index} | {item.call_id || "unknown"}
                </span>
                {item.status === "FAILED" ? (
                  <span className="text-rose-700">{item.error}</span>
                ) : (
                  <div className="flex items-center gap-2">
                    <StatusBadge value={item.compliance_status || "COMPLETED"} />
                    {item.evaluation_id && (
                      <button
                        onClick={() => onInspect(item.evaluation_id!)}
                        className="text-indigo-600 hover:underline font-medium"
                      >
                        Inspect
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
