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
    <span className="inline-flex items-center gap-2 whitespace-nowrap font-mono text-[11px] font-medium uppercase tracking-wider text-ink-900">
      <span className={`h-2.5 w-2.5 ${STATUS_MARK[status]}`} aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function ColorSpaceBadge({ space }: { space: string }) {
  const cmyk = space === "CMYK";
  return (
    <span
      className={`inline-flex items-center gap-1 border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider ${cmyk ? "border-alert-700 text-alert-700" : "border-ink-300 text-ink-700"}`}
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
    <header className="flex flex-wrap items-end justify-between gap-4 border-b border-ink-900 px-8 pb-5 pt-8">
      <div>
        <h1 className="font-display text-4xl text-ink-900">{title}</h1>
        {subtitle && <p className="mt-2 text-sm text-ink-500">{subtitle}</p>}
      </div>
      <div className="flex gap-2">{actions}</div>
    </header>
  );
}

export function Empty({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="mx-auto max-w-md border border-dashed border-ink-300 p-10 text-center">
      <p className="font-display text-xl text-ink-900">{title}</p>
      <p className="mt-2 text-sm text-ink-500">{body}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export const fmtDate = (value: string) => new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
export const fmtDateTime = (value: string) => new Date(value.endsWith("Z") || /[+-]\d\d:\d\d$/.test(value) ? value : value + "Z").toLocaleString();
