import { AlertTriangle } from "lucide-react";
import { ReactNode } from "react";
import { STATUS_LABEL, Status } from "../types";

const STATUS_MARK: Record<Status, string> = {
  draft: "border border-ink-500 bg-white",
  in_review: "bg-amber-400",
  changes_requested: "bg-alert-600",
  approved: "bg-emerald-600",
  distributed: "bg-ink-900",
};

export function StatusBadge({ status }: { status: Status }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap font-mono text-[11px] font-medium text-ink-900">
      <span className={`h-2.5 w-2.5 ${STATUS_MARK[status]}`} aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function ColorSpaceBadge({ space }: { space: string }) {
  const cmyk = space === "CMYK";
  return (
    <span
      className={`inline-flex items-center gap-1 border px-1.5 py-0.5 font-mono text-[11px] font-medium ${cmyk ? "border-alert-700 text-alert-700" : "border-ink-300 text-ink-700"}`}
      title={cmyk ? "CMYK source. Web and social use an sRGB derivative." : undefined}
    >
      {cmyk && <AlertTriangle size={12} />} {space}
    </span>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="kicker flex items-center justify-center gap-3 p-12" role="status">
      <span className="h-3 w-3 animate-spin border-2 border-ink-900 border-t-transparent" aria-hidden="true" /> {label ?? "Loading"}
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="m-6 border-l-4 border-alert-700 bg-alert-100 p-4 text-sm text-alert-700">
      <p>{message}</p>
      {onRetry && <button onClick={onRetry} className="btn-secondary mt-3">Try again</button>}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <header className="page-enter px-5 py-16 text-center">
      <h1 className="font-display text-5xl md:text-7xl">{title}</h1>
      {subtitle && <p className="mt-4 text-xl">{subtitle}</p>}
      <div className="mt-7 flex justify-center gap-3">{actions}</div>
    </header>
  );
}

export function Empty({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="mx-auto max-w-md rounded-xl border border-ink-200 bg-white p-10 shadow-sm text-center">
      <p className="font-display text-xl text-ink-900">{title}</p>
      <p className="mt-2 text-sm text-ink-500">{body}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export const fmtDate = (value: string) => new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
export const fmtDateTime = (value: string) => new Date(value.endsWith("Z") || /[+-]\d\d:\d\d$/.test(value) ? value : value + "Z").toLocaleString();
