import React, { useState } from "react";
import { AlertTriangle, ArrowLeft, CheckCircle, CheckCircle2, ShieldAlert, UserCheck, XCircle } from "lucide-react";
import { api } from "../api/client";
import { Evaluation } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface ConversationDetailProps {
  evaluation: Evaluation | null;
  onBack: () => void;
  onReviewed: () => void;
}

export const ConversationDetail: React.FC<ConversationDetailProps> = ({
  evaluation,
  onBack,
  onReviewed,
}) => {
  const [rationale, setRationale] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!evaluation) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
        Select an evaluation from Results or Overview to inspect turn-by-turn evidence.
      </div>
    );
  }

  const violationsByTurn = new Map<number, typeof evaluation.violations>();
  for (const v of evaluation.violations) {
    const list = violationsByTurn.get(v.turn_index) || [];
    list.push(v);
    violationsByTurn.set(v.turn_index, list);
  }

  const quickReview = async (decision: "APPROVE_FINDING" | "REJECT_FALSE_POSITIVE" | "ESCALATE") => {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    const defaultNotes = {
      APPROVE_FINDING: "Confirmed policy violation during evidence inspection.",
      REJECT_FALSE_POSITIVE: "Dismissed as false positive after reading full transcript.",
      ESCALATE: "Escalated to Risk Lead from Evidence Viewer.",
    };
    try {
      const updated = await api.submitReview(evaluation.id, {
        reviewer_id: "compliance-officer-01",
        decision,
        rationale: rationale.trim() || defaultNotes[decision],
      });
      setRationale("");
      setFeedback(`Saved: ${updated.review_status.replace(/_/g, " ")}`);
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <button
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Results
        </button>
        <div className="text-xs font-mono text-slate-500">
          Ruleset {evaluation.ruleset_version} | Hash {evaluation.transcript_hash.slice(0, 12)}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-wider text-slate-500 font-semibold">
              Call Evaluation Record
            </p>
            <h2 className="text-xl font-bold text-slate-900 font-mono mt-1">
              {evaluation.call_id}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              ID: <span className="font-mono">{evaluation.id}</span> | Agent:{" "}
              {evaluation.agent_id || "N/A"} | LLM Layer: {evaluation.llm_status} | Latency:{" "}
              {evaluation.latency_ms} ms
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge value={evaluation.compliance_status} />
            <StatusBadge value={evaluation.highest_severity} />
            <StatusBadge value={evaluation.review_status} />
            <div className="px-3 py-1 rounded-lg bg-slate-900 text-white text-xs font-semibold">
              Risk Score: {evaluation.risk_score} / 100
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Transcript & Inline Evidence Highlights ({evaluation.turn_count} turns)
          </h3>
          <div className="space-y-3">
            {evaluation.raw_transcript_json.map((turn) => {
              const turnViolations = violationsByTurn.get(turn.turn_index) || [];
              const hasIssue = turnViolations.length > 0;
              return (
                <div
                  key={turn.turn_index}
                  className={`rounded-lg p-4 border ${
                    hasIssue
                      ? "bg-rose-50/70 border-rose-300"
                      : turn.speaker === "agent"
                      ? "bg-slate-50 border-slate-200"
                      : "bg-white border-slate-200"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold uppercase tracking-wide ${
                        turn.speaker === "agent"
                          ? "bg-indigo-100 text-indigo-800"
                          : "bg-slate-200 text-slate-800"
                      }`}
                    >
                      Turn {turn.turn_index} — {turn.speaker}
                    </span>
                    {hasIssue && (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
                        <ShieldAlert className="w-3.5 h-3.5" />
                        {turnViolations.length} Finding(s)
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-slate-800 leading-relaxed">{turn.text}</p>

                  {turnViolations.map((v) => (
                    <div
                      key={v.id}
                      className="mt-3 p-3 rounded-md bg-white border border-rose-200 text-xs space-y-1"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-semibold text-rose-700">{v.policy_id}</span>
                        <span className="font-semibold text-slate-900">{v.policy_name}</span>
                        <StatusBadge value={v.severity} />
                        <StatusBadge value={v.finding_type} />
                      </div>
                      <p className="text-slate-700">{v.explanation}</p>
                      <p className="font-mono text-[11px] text-slate-600 bg-slate-50 p-1.5 rounded">
                        Evidence: "{v.excerpt}"
                      </p>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Automated Findings Summary</h3>
            {evaluation.violations.length === 0 ? (
              <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                Zero policy violations or invariant breaches detected.
              </p>
            ) : (
              <div className="space-y-2.5">
                {evaluation.violations.map((v) => (
                  <div key={v.id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-indigo-700">{v.policy_id}</span>
                      <StatusBadge value={v.severity} />
                    </div>
                    <p className="font-medium text-slate-900">{v.policy_name}</p>
                    <p className="text-slate-600">
                      Speaker: <span className="font-semibold uppercase">{v.speaker}</span> | Confidence:{" "}
                      {Math.round(v.confidence * 100)}%
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {evaluation.compliance_status !== "COMPLIANT" && (
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-semibold text-slate-900">Quick Review Decision</h3>
              {feedback && (
                <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>{feedback}</span>
                </div>
              )}
              {error && (
                <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
                  {error}
                </div>
              )}
              <input
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Optional note (auto-filled if blank)"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <div className="flex flex-col gap-2">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickReview("APPROVE_FINDING")}
                  className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
                >
                  <CheckCircle className="w-3.5 h-3.5" />
                  Approve Violation
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickReview("REJECT_FALSE_POSITIVE")}
                  className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-slate-700 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
                >
                  <XCircle className="w-3.5 h-3.5" />
                  Reject (False Positive)
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickReview("ESCALATE")}
                  className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700 disabled:opacity-50"
                >
                  <AlertTriangle className="w-3.5 h-3.5" />
                  Escalate to Risk Lead
                </button>
              </div>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <div className="flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-indigo-600" />
              <h3 className="text-sm font-semibold text-slate-900">Human Review History</h3>
            </div>
            {evaluation.reviews.length === 0 ? (
              <p className="text-xs text-slate-500">No reviewer decisions recorded yet.</p>
            ) : (
              <div className="space-y-2.5">
                {evaluation.reviews.map((rev) => (
                  <div
                    key={rev.id}
                    className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900">{rev.reviewer_id}</span>
                      <StatusBadge value={rev.new_review_status} />
                    </div>
                    <p className="text-slate-700">{rev.rationale}</p>
                    <p className="text-[11px] text-slate-500">
                      Preserved Automated Status: {rev.preserved_compliance_status} (Risk{" "}
                      {rev.preserved_risk_score})
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
