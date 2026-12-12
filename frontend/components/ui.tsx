// Shared UI primitives — cards, badges, buttons, inputs, empty states.
import React from "react";

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>{children}</div>;
}
export function CardHeader({ title, sub, action }: { title: string; sub?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
      <div>
        <h2 className="text-base font-semibold text-navy-900">{title}</h2>
        {sub ? <p className="mt-0.5 text-sm text-muted">{sub}</p> : null}
      </div>
      {action}
    </div>
  );
}
export function Btn({ children, onClick, variant = "primary", type = "button", disabled, className = "", title }: {
  children: React.ReactNode; onClick?: () => void; variant?: "primary" | "secondary" | "ghost" | "danger" | "gold";
  type?: "button" | "submit"; disabled?: boolean; className?: string; title?: string;
}) {
  const styles = {
    primary: "bg-emerald-700 text-white hover:bg-emerald-800",
    secondary: "border border-slate-300 bg-white text-navy-900 hover:bg-slate-50",
    ghost: "text-emerald-700 hover:bg-emerald-50",
    danger: "bg-red-600 text-white hover:bg-red-700",
    gold: "bg-gold text-navy-950 hover:bg-gold-light",
  }[variant];
  return (
    <button type={type} onClick={onClick} disabled={disabled} title={title}
      className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${styles} ${className}`}>
      {children}
    </button>
  );
}
export function Badge({ children, tone = "slate" }: { children: React.ReactNode; tone?: "slate" | "green" | "amber" | "red" | "indigo" | "violet" }) {
  const tones: Record<string, string> = {
    slate: "bg-slate-100 text-slate-700", green: "bg-emerald-100 text-emerald-800",
    amber: "bg-gold/15 text-[#A34E08]", red: "bg-red-100 text-red-800",
    indigo: "bg-emerald-100 text-emerald-800", violet: "bg-slate-100 text-slate-700",
  };
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}
export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-navy-900">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-xs text-muted">{hint}</span> : null}
    </label>
  );
}
export const inputCls = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 placeholder:text-slate-400";
export function Empty({ title, sub }: { title: string; sub?: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      <p className="font-medium text-navy-900">{title}</p>
      {sub ? <p className="mt-1 text-sm text-muted">{sub}</p> : null}
    </div>
  );
}
export function Denied({ action }: { action: string }) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 px-5 py-4">
      <p className="font-semibold text-red-800">Permission denied</p>
      <p className="mt-1 text-sm text-red-700">Your account role cannot perform “{action}”. Ask your university administrator if you need this access. This attempt was written to the audit log.</p>
    </div>
  );
}
export function ProgressBar({ value }: { value: number }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
      <div className="h-full rounded-full bg-emerald-700" style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-slate-200 ${className}`} aria-hidden="true" />;
}

/** Honest live-mode empty state for sections whose API is not connected
 *  yet in the pilot — shown instead of any fictional/demo rows. */
export function LiveEmpty({ title, sub }: { title: string; sub?: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      <p className="font-medium text-navy-900">{title}</p>
      <p className="mx-auto mt-1 max-w-md text-sm text-muted">{sub ?? "Nothing here yet. Records will appear here once they are created in the live system."}</p>
    </div>
  );
}

/** HMAC seal state for BASR decisions / viva results. Tamper-evidence
 *  only — never a legal signature. "Sealed" shows only when a seal
 *  exists; verification is a separate staff action. */
export function SealBadge({ configured, sealed, verified }: {
  configured?: boolean; sealed?: boolean; verified?: boolean | null;
}) {
  if (!configured) return <Badge tone="slate">Seal not configured</Badge>;
  if (!sealed) return <Badge tone="amber">Not sealed</Badge>;
  if (verified === true) return <Badge tone="green">Sealed ✓ verified</Badge>;
  if (verified === false) return <Badge tone="red">Seal invalid — record changed</Badge>;
  return <Badge tone="green">Sealed ✓</Badge>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 px-1 py-6 text-sm text-muted" role="status">
      <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-emerald-700" aria-hidden="true" />
      {label}
    </div>
  );
}
