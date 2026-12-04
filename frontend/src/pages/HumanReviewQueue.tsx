import React, { useState } from "react";
import { AlertTriangle, CheckCircle, CheckCircle2, XCircle } from "lucide-react";
import { api } from "../api/client";
import { Evaluation } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface HumanReviewQueueProps {
  queue: Evaluation[];
  onReviewed: () => void;
  onInspect: (id: string) => void;
}

const DEFAULT_RATIONALES: Record<"APPROVE_FINDING" | "REJECT_FALSE_POSITIVE" | "ESCALATE", string> = {
  APPROVE_FINDING: "Confirmed policy violation upon human compliance review.",
  REJECT_FALSE_POSITIVE: "Dismissed as false positive after reviewing speaker context.",
  ESCALATE: "Escalated to Risk Lead for urgent compliance investigation.",
};

const QUICK_CHIPS = [
  "Confirmed inappropriate/abusive language",
  "Confirmed financial or PII policy breach",
  "False positive — customer quoting third party",
  "Escalate for legal & risk review",
];

export const HumanReviewQueue: React.FC<HumanReviewQueueProps> = ({
  queue,
  onReviewed,
  onInspect,
}) => {
  const [selectedId, setSelectedId] = useState<string>(queue[0]?.id || "");
  const [reviewerId, setReviewerId] = useState("compliance-officer-01");
  const [rationale, setRationale] = useState("");
  const [statusFilter, setStatusFilter] = useState("PENDING_REVIEW");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const counts = {
    ALL: queue.length,
    PENDING_REVIEW: queue.filter((q) => q.review_status === "PENDING_REVIEW").length,
    APPROVED_FINDING: queue.filter((q) => q.review_status === "APPROVED_FINDING").length,
    REJECTED_FALSE_POSITIVE: queue.filter((q) => q.review_status === "REJECTED_FALSE_POSITIVE").length,
    ESCALATED: queue.filter((q) => q.review_status === "ESCALATED").length,
  };

  const visibleQueue = queue.filter((q) => !statusFilter || q.review_status === statusFilter);
  const activeItem =
    visibleQueue.find((q) => q.id === selectedId) || visibleQueue[0] || null;

  const submitDecision = async (decision: "APPROVE_FINDING" | "REJECT_FALSE_POSITIVE" | "ESCALATE") => {
    if (!activeItem) return;
    const effectiveReviewer = reviewerId.trim() || "compliance-officer-01";
    const effectiveRationale = rationale.trim() || DEFAULT_RATIONALES[decision];

    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await api.submitReview(activeItem.id, {
        reviewer_id: effectiveReviewer,
        decision,
        rationale: effectiveRationale,
      });
      setRationale("");
      setSuccessMsg(
        `Saved ${updated.review_status.replace(/_/g, " ")} for ${updated.call_id} (automated status ${updated.compliance_status} & risk score ${updated.risk_score} preserved).`
      );
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Human-in-the-Loop Compliance Queue</h3>
          <p className="text-xs text-slate-500">
            Reviewer decisions are recorded in the audit log without overwriting original automated findings
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setSuccessMsg(null);
          }}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="PENDING_REVIEW">Pending Review ({counts.PENDING_REVIEW})</option>
          <option value="">All Flagged Evaluations ({counts.ALL})</option>
          <option value="APPROVED_FINDING">Approved Findings ({counts.APPROVED_FINDING})</option>
          <option value="REJECTED_FALSE_POSITIVE">
            Rejected False Positives ({counts.REJECTED_FALSE_POSITIVE})
          </option>
          <option value="ESCALATED">Escalated ({counts.ESCALATED})</option>
        </select>
      </div>

      {successMsg && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 flex items-center gap-2 text-sm text-emerald-800">
          <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
          <span>{successMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
            Flagged Queue ({visibleQueue.length})
          </div>
          <div className="divide-y divide-slate-100 max-h-[560px] overflow-y-auto">
            {visibleQueue.map((item) => (
              <button
                key={item.id}
                onClick={() => {
                  setSelectedId(item.id);
                  setError(null);
                }}
                className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition-colors ${
                  activeItem?.id === item.id ? "bg-indigo-50/70 border-l-4 border-l-indigo-600" : ""
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-slate-900">
                    {item.call_id}
                  </span>
                  <StatusBadge value={item.highest_severity} />
                </div>
                <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500">
                  <span>
                    Risk {item.risk_score} | {item.violation_count} finding(s)
                  </span>
                  <StatusBadge value={item.review_status} />
                </div>
              </button>
            ))}
            {visibleQueue.length === 0 && (
              <div className="p-6 text-center text-xs text-slate-400">
                No items in this review filter. Switch the filter dropdown above to view reviewed calls.
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
          {!activeItem ? (
            <p className="text-sm text-slate-500 text-center py-12">
              Select a flagged evaluation from the queue to review.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200">
                <div>
                  <h4 className="text-base font-bold text-slate-900 font-mono">
                    {activeItem.call_id}
                  </h4>
                  <p className="text-xs text-slate-500">
                    Automated Status: {activeItem.compliance_status} | Score: {activeItem.risk_score}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={activeItem.review_status} />
                  <button
                    onClick={() => onInspect(activeItem.id)}
                    className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Full Transcript
                  </button>
                </div>
              </div>

              <div className="space-y-2.5">
                <h5 className="text-xs font-semibold uppercase text-slate-500">
                  Evidence-Backed Findings
                </h5>
                {activeItem.violations.map((v) => (
                  <div
                    key={v.id}
                    className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-semibold text-rose-700">{v.policy_id}</span>
                      <span className="font-semibold text-slate-900">{v.policy_name}</span>
                      <StatusBadge value={v.severity} />
                      <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-700 font-semibold uppercase text-[10px]">
                        Speaker: {v.speaker}
                      </span>
                    </div>
                    <p className="text-slate-700">{v.explanation}</p>
                    <p className="font-mono bg-white p-2 rounded border border-slate-200 text-slate-800">
                      Turn {v.turn_index} ({v.speaker}): "{v.excerpt}"
                    </p>
                  </div>
                ))}
              </div>

              {activeItem.reviews.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-slate-100">
                  <h5 className="text-xs font-semibold uppercase text-slate-500">
                    Recorded Review Decisions ({activeItem.reviews.length})
                  </h5>
                  {activeItem.reviews.map((rev) => (
                    <div
                      key={rev.id}
                      className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs flex items-center justify-between gap-2"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">{rev.reviewer_id}</span>:{" "}
                        <span className="text-slate-700">{rev.rationale}</span>
                      </div>
                      <StatusBadge value={rev.new_review_status} />
                    </div>
                  ))}
                </div>
              )}

              <div className="pt-4 border-t border-slate-200 space-y-3">
                {error && (
                  <div className="bg-rose-50 border border-rose-200 rounded-lg p-2.5 text-xs text-rose-800">
                    {error}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Reviewer ID
                    </label>
                    <input
                      value={reviewerId}
                      onChange={(e) => setReviewerId(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 mb-1">
                      Decision Rationale (optional — auto-filled if blank)
                    </label>
                    <input
                      value={rationale}
                      onChange={(e) => setRationale(e.target.value)}
                      placeholder="Add optional note or click a preset below..."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {QUICK_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => setRationale(chip)}
                      className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-slate-200 text-[11px] text-slate-700 transition-colors"
                    >
                      + {chip}
                    </button>
                  ))}
                </div>

                <div className="flex flex-wrap gap-3 pt-1">
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => submitDecision("APPROVE_FINDING")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
                  >
                    <CheckCircle className="w-4 h-4" />
                    {submitting ? "Saving..." : "Approve Violation"}
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => submitDecision("REJECT_FALSE_POSITIVE")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-700 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
                  >
                    <XCircle className="w-4 h-4" />
                    Reject (False Positive)
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => submitDecision("ESCALATE")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700 disabled:opacity-50"
                  >
                    <AlertTriangle className="w-4 h-4" />
                    Escalate to Risk Lead
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
