import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Database,
  History,
  Menu,
  MessageSquareText,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type { HealthResponse } from "../types/api";

const NAV_ITEMS = [
  { to: "/", label: "Ask & Answer Studio", icon: MessageSquareText, end: true },
  { to: "/debugger", label: "Retrieval Debugger", icon: SlidersHorizontal, end: false },
  { to: "/corpus", label: "Corpus & Chunks", icon: Database, end: false },
  { to: "/evaluation", label: "Evaluation & Ablation", icon: BarChart3, end: false },
  { to: "/failures", label: "Failure Inspector", icon: AlertOctagon, end: false },
  { to: "/history", label: "Query History & Audit", icon: History, end: false },
];

export function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getHealth()
      .then((h) => {
        if (active) setHealth(h);
      })
      .catch(() => {
        // Sidebar shows offline badge gracefully
      });
    return () => {
      active = false;
    };
  }, []);

  const navContent = (
    <div className="flex h-full flex-col bg-[#0F172A] text-slate-200">
      <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-white">Veritas RAG</div>
            <div className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              Verification Workbench
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation menu"
          className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-blue-600/20 text-white ring-1 ring-inset ring-blue-500/40"
                  : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0 text-blue-400" aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800 p-4 text-xs">
        <div className="rounded-lg bg-slate-900/90 p-3 ring-1 ring-slate-800">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 font-semibold text-slate-200">
              <Activity className="h-3.5 w-3.5 text-teal-400" />
              Engine Status
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold ${
                health?.status === "ok"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : "bg-amber-500/15 text-amber-300"
              }`}
            >
              {health?.status === "ok" ? "ONLINE" : "CONNECTING"}
            </span>
          </div>
          {health && (
            <dl className="mt-2.5 space-y-1 text-[11px] text-slate-400">
              <div className="flex justify-between">
                <dt>Indexed Docs</dt>
                <dd className="font-mono text-slate-200 tabular-nums">{health.document_count}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Embedder</dt>
                <dd className="max-w-[130px] truncate font-mono text-slate-200" title={health.embedding_model}>
                  {health.embedder_backend === "hash" ? "hash-384" : health.embedding_model.split("/").pop()}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt>Cloud Egress</dt>
                <dd className="font-mono text-teal-300">
                  {health.cloud_providers_enabled ? "OPT-IN" : "OFFLINE"}
                </dd>
              </div>
            </dl>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 w-64 max-w-[82vw]">{navContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            className="rounded-md p-1.5 text-slate-700 hover:bg-slate-100"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold text-slate-900">Veritas RAG Workbench</span>
          <span className="font-mono text-[11px] font-semibold text-teal-700">
            {health?.document_count ?? "—"} docs
          </span>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
