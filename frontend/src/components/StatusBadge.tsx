import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, XCircle } from "lucide-react";
import type { ClaimStatus } from "../types/api";

export function ClaimStatusBadge({ status }: { status: ClaimStatus }) {
  if (status === "SUPPORTED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        SUPPORTED
      </span>
    );
  }
  if (status === "PARTIAL") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-inset ring-amber-600/25">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        PARTIAL
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700 ring-1 ring-inset ring-rose-600/20">
      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
      UNSUPPORTED
    </span>
  );
}

export function DocStatusBadge({ status }: { status: string }) {
  const upper = status.toUpperCase();
  if (upper === "SUPERSEDED") {
    return (
      <span className="inline-flex items-center rounded bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
        SUPERSEDED
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded bg-teal-50 px-2 py-0.5 text-[11px] font-semibold text-teal-800 ring-1 ring-inset ring-teal-600/20">
      {upper}
    </span>
  );
}

export function AbstentionBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700 ring-1 ring-inset ring-slate-500/20">
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      ABSTAINED
    </span>
  );
}

export function InjectionBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700 ring-1 ring-inset ring-red-600/25">
      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
      INJECTION NEUTRALIZED
    </span>
  );
}
