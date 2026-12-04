import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "./api/client";
import { Sidebar } from "./components/Sidebar";
import { AnalyticsReports } from "./pages/AnalyticsReports";
import { AuditLogs } from "./pages/AuditLogs";
import { ConversationDetail } from "./pages/ConversationDetail";
import { EvaluationResults } from "./pages/EvaluationResults";
import { HumanReviewQueue } from "./pages/HumanReviewQueue";
import { OverviewDashboard } from "./pages/OverviewDashboard";
import { PolicyManagement } from "./pages/PolicyManagement";
import { UploadEvaluate } from "./pages/UploadEvaluate";
import {
  AnalyticsSummary,
  AuditLog,
  AuditVerifyResult,
  Evaluation,
  PageKey,
  Policy,
} from "./types";

const PAGE_TITLES: Record<PageKey, string> = {
  overview: "Overview Dashboard",
  upload: "Upload & Evaluate Transcripts",
  evaluations: "Evaluation Results",
  detail: "Conversation Detail & Evidence Viewer",
  policies: "Policy Management",
  review: "Human Review Queue",
  audit: "Audit Logs & Integrity Verification",
  analytics: "Analytics & Compliance Reports",
};

export function App() {
  const [page, setPage] = useState<PageKey>("overview");
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [evaluations, setEvaluations] = useState<Evaluation[]>([]);
  const [selectedEvaluation, setSelectedEvaluation] = useState<Evaluation | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [reviewQueue, setReviewQueue] = useState<Evaluation[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [chainStatus, setChainStatus] = useState<AuditVerifyResult | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const loadAll = useCallback(async () => {
    setRefreshing(true);
    try {
      const [sumRes, evalRes, polRes, queueRes, logRes, verifyRes] = await Promise.all([
        api.getAnalyticsSummary(),
        api.listEvaluations({ limit: 200 }),
        api.listPolicies(),
        api.getReviewQueue(),
        api.listAuditLogs(),
        api.verifyAuditChain(),
      ]);
      setSummary(sumRes);
      setEvaluations(evalRes.items);
      setPolicies(polRes);
      setReviewQueue(queueRes);
      setAuditLogs(logRes);
      setChainStatus(verifyRes);
      setSelectedEvaluation((prev) => {
        if (!prev) return evalRes.items[0] || null;
        return evalRes.items.find((e) => e.id === prev.id) || prev;
      });
    } catch (err) {
      console.error("Failed to fetch dashboard state:", err);
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, []);

  const handleSelectEvaluation = async (id: string) => {
    try {
      const detail = await api.getEvaluation(id);
      setSelectedEvaluation(detail);
      setPage("detail");
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <Sidebar
        activePage={page}
        onNavigate={setPage}
        pendingReviewCount={summary?.pending_review_count ?? 0}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">{PAGE_TITLES[page]}</h1>
            <p className="text-xs text-slate-500">
              Continuous Voice-Agent Policy Auditing & Deterministic Safety Invariant Platform
            </p>
          </div>
          <button
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
          {page === "overview" && (
            <OverviewDashboard
              summary={summary}
              recentEvaluations={evaluations}
              onSelectEvaluation={handleSelectEvaluation}
              onStartUpload={() => setPage("upload")}
            />
          )}
          {page === "upload" && (
            <UploadEvaluate
              onEvaluated={() => {
                loadAll();
              }}
              onInspect={handleSelectEvaluation}
            />
          )}
          {page === "evaluations" && (
            <EvaluationResults
              evaluations={evaluations}
              onSelectEvaluation={handleSelectEvaluation}
            />
          )}
          {page === "detail" && (
            <ConversationDetail
              evaluation={selectedEvaluation}
              onBack={() => setPage("evaluations")}
              onReviewed={loadAll}
            />
          )}
          {page === "policies" && <PolicyManagement policies={policies} onRefresh={loadAll} />}
          {page === "review" && (
            <HumanReviewQueue
              queue={reviewQueue}
              onReviewed={loadAll}
              onInspect={handleSelectEvaluation}
            />
          )}
          {page === "audit" && (
            <AuditLogs
              logs={auditLogs}
              chainStatus={chainStatus}
              onVerifyChain={() => api.verifyAuditChain().then(setChainStatus)}
            />
          )}
          {page === "analytics" && <AnalyticsReports />}
        </main>
      </div>
    </div>
  );
}

export default App;
