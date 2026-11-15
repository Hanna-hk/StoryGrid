import { Check, ChevronDown, Loader2, MessageSquareWarning, Send, Truck } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../api";
import { useApp } from "../context";
import { EditionDetail, Role, Status, WorkflowAction } from "../types";
import { StatusBadge, fmtDateTime } from "./ui";

const STEPS: { status: Status; label: string }[] = [
  { status: "draft", label: "Draft" },
  { status: "in_review", label: "Pending review" },
  { status: "approved", label: "Approved" },
  { status: "distributed", label: "Scheduled" },
];

function stepIndex(status: Status): number {
  if (status === "changes_requested") return 0;
  return STEPS.findIndex((s) => s.status === status);
}

function allowed(action: WorkflowAction, role: Role, status: Status): boolean {
  switch (action) {
    case "submit": return (role === "editor" || role === "art_director") && (status === "draft" || status === "changes_requested");
    case "approve": return role === "publisher" && status === "in_review";
    case "request_changes": return (role === "publisher" || role === "art_director") && status === "in_review";
    case "distribute": return role === "publisher" && status === "approved";
  }
}

const BUTTONS: { action: WorkflowAction; label: string; icon: typeof Send; style: string }[] = [
  { action: "submit", label: "Submit for review", icon: Send, style: "btn-primary" },
  { action: "approve", label: "Approve", icon: Check, style: "btn-primary" },
  { action: "request_changes", label: "Request changes", icon: MessageSquareWarning, style: "btn-danger" },
  { action: "distribute", label: "Approve & schedule", icon: Truck, style: "btn-primary" },
];

export default function WorkflowBar({ edition, onChange }: { edition: EditionDetail; onChange: (e: EditionDetail) => void }) {
  const { role, reviewer, notify } = useApp();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<WorkflowAction | null>(null);
  const [showLog, setShowLog] = useState(false);
  const current = stepIndex(edition.status);
  const actions = BUTTONS.filter((b) => allowed(b.action, role, edition.status));

  async function run(action: WorkflowAction) {
    if (!reviewer.trim()) return notify("error", "Enter your name in the sidebar first. It goes in the approval log.");
    if (action === "request_changes" && !comment.trim()) return notify("error", "Add a note describing the changes.");
    setBusy(action);
    try {
      const updated = await api.workflow(edition.id, action, reviewer, comment);
      onChange(updated);
      setComment("");
      notify("success", `Status is now ${updated.status.replace("_", " ")}.`);
    } catch (err) {
      notify("error", errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="border-b border-ink-200 bg-white px-6 py-3" aria-label="Approval workflow">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <ol className="flex items-center gap-2 text-xs">
          {STEPS.map((step, index) => (
            <li key={step.status} className="flex items-center gap-2">
              <span className={`border px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider ${index < current ? "border-ink-900 text-ink-900" : index === current ? "border-ink-900 bg-ink-900 text-white" : "border-ink-200 text-ink-300"}`}>{step.label}</span>
              {index < STEPS.length - 1 && <span className="h-px w-4 bg-ink-200" />}
            </li>
          ))}
        </ol>
        {edition.status === "changes_requested" && <StatusBadge status="changes_requested" />}
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {actions.length === 0 && <span className="text-xs text-ink-500">No actions for your role at this status.</span>}
          {(actions.some((a) => a.action === "request_changes") || actions.some((a) => a.action === "submit")) && (
            <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Note (required to request changes)" aria-label="Workflow note" className="input w-64" maxLength={2000} />
          )}
          {actions.map(({ action, label, icon: Icon, style }) => (
            <button key={action} className={style} disabled={busy !== null} onClick={() => run(action)}>
              {busy === action ? <Loader2 size={16} className="animate-spin" /> : <Icon size={16} />} {label}
            </button>
          ))}
          <button className="btn-secondary" onClick={() => setShowLog(!showLog)} aria-expanded={showLog}>
            Log ({edition.approvals.length}) <ChevronDown size={14} className={showLog ? "rotate-180" : ""} />
          </button>
        </div>
      </div>
      {showLog && (
        <ul className="mt-3 max-h-48 divide-y divide-ink-100 overflow-y-auto rounded-md border border-ink-200 text-sm">
          {edition.approvals.length === 0 && <li className="p-3 text-ink-500">No decisions yet.</li>}
          {edition.approvals.map((a) => (
            <li key={a.id} className="p-3">
              <p><span className="font-medium">{a.reviewer}</span> <span className="text-ink-500">({a.role.replace("_", " ")})</span> {a.decision.replace("_", " ")}</p>
              {a.comment && <p className="mt-0.5 text-ink-700">{a.comment}</p>}
              <p className="mt-0.5 text-xs text-ink-500">{fmtDateTime(a.created_at)}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
