import React from "react";
import {
  BarChart3,
  CheckSquare,
  FileSearch,
  History,
  LayoutDashboard,
  ShieldAlert,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";
import { PageKey } from "../types";
import { BrandLogo } from "./BrandLogo";

interface SidebarProps {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  pendingReviewCount: number;
}

const NAV_ITEMS: { key: PageKey; label: string; icon: React.ReactNode }[] = [
  { key: "overview", label: "Overview Dashboard", icon: <LayoutDashboard className="w-4 h-4" /> },
  { key: "upload", label: "Upload & Evaluate", icon: <UploadCloud className="w-4 h-4" /> },
  { key: "evaluations", label: "Evaluation Results", icon: <FileSearch className="w-4 h-4" /> },
  { key: "detail", label: "Evidence Viewer", icon: <ShieldAlert className="w-4 h-4" /> },
  { key: "policies", label: "Policy Management", icon: <ShieldCheck className="w-4 h-4" /> },
  { key: "review", label: "Human Review Queue", icon: <CheckSquare className="w-4 h-4" /> },
  { key: "audit", label: "Audit Logs", icon: <History className="w-4 h-4" /> },
  { key: "analytics", label: "Analytics & Reports", icon: <BarChart3 className="w-4 h-4" /> },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onNavigate,
  pendingReviewCount,
}) => {
  return (
    <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0 min-h-screen border-r border-slate-800">
      <div className="px-5 py-5 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <BrandLogo className="w-9 h-9 shrink-0" />
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">Yubi Voice Safety</p>
            <p className="text-[11px] text-slate-400">Invariant Verification Engine</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive = activePage === item.key;
          return (
            <button
              key={item.key}
              onClick={() => onNavigate(item.key)}
              className={`w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? "bg-indigo-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5">
                {item.icon}
                <span>{item.label}</span>
              </span>
              {item.key === "review" && pendingReviewCount > 0 && (
                <span className="px-2 py-0.5 text-[11px] font-semibold rounded-full bg-amber-500 text-slate-950">
                  {pendingReviewCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="px-5 py-4 border-t border-slate-800 text-xs text-slate-400 space-y-1">
        <p className="font-medium text-slate-300">Deterministic + Advisory AI</p>
        <p>100K/day Audit Architecture</p>
      </div>
    </aside>
  );
};
