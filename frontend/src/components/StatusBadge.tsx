import React from "react";

const STYLES: Record<string, string> = {
  COMPLIANT: "bg-emerald-50 text-emerald-700 border-emerald-200",
  NON_COMPLIANT: "bg-rose-50 text-rose-700 border-rose-200",
  POTENTIAL_VIOLATION: "bg-amber-50 text-amber-700 border-amber-200",
  NEEDS_HUMAN_REVIEW: "bg-indigo-50 text-indigo-700 border-indigo-200",
  FAILED: "bg-slate-100 text-slate-700 border-slate-300",

  CRITICAL: "bg-rose-100 text-rose-800 border-rose-300",
  HIGH: "bg-orange-100 text-orange-800 border-orange-300",
  MEDIUM: "bg-amber-100 text-amber-800 border-amber-300",
  LOW: "bg-sky-100 text-sky-800 border-sky-300",
  NONE: "bg-slate-100 text-slate-600 border-slate-200",

  PENDING_REVIEW: "bg-amber-50 text-amber-800 border-amber-200",
  APPROVED_FINDING: "bg-rose-50 text-rose-800 border-rose-200",
  REJECTED_FALSE_POSITIVE: "bg-slate-100 text-slate-700 border-slate-300",
  ESCALATED: "bg-purple-50 text-purple-800 border-purple-200",
  NOT_REQUIRED: "bg-emerald-50 text-emerald-700 border-emerald-200",

  CONFIRMED_VIOLATION: "bg-rose-50 text-rose-700 border-rose-200",
};

export const StatusBadge: React.FC<{ value: string; className?: string }> = ({
  value,
  className = "",
}) => {
  const style = STYLES[value] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border ${style} ${className}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
};
