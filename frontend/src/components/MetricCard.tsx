import React from "react";

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  accent?: "slate" | "emerald" | "rose" | "amber" | "indigo";
  icon?: React.ReactNode;
}

const ACCENT_RING: Record<string, string> = {
  slate: "border-slate-200",
  emerald: "border-l-4 border-l-emerald-500 border-slate-200",
  rose: "border-l-4 border-l-rose-500 border-slate-200",
  amber: "border-l-4 border-l-amber-500 border-slate-200",
  indigo: "border-l-4 border-l-indigo-500 border-slate-200",
};

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  subtitle,
  accent = "slate",
  icon,
}) => {
  return (
    <div
      className={`bg-white rounded-xl border ${ACCENT_RING[accent]} p-5 shadow-sm flex items-start justify-between`}
    >
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{title}</p>
        <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">{value}</p>
        {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
      </div>
      {icon && <div className="p-2.5 rounded-lg bg-slate-50 text-slate-600">{icon}</div>}
    </div>
  );
};
