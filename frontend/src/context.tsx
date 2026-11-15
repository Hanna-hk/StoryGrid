import { createContext, ReactNode, useCallback, useContext, useMemo, useState } from "react";
import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import { setApiRole } from "./api";
import type { Role } from "./types";

type Kind = "success" | "error" | "info";
interface Toast { id: number; kind: Kind; message: string }
interface AppState {
  role: Role;
  setRole: (role: Role) => void;
  reviewer: string;
  setReviewer: (name: string) => void;
  notify: (kind: Kind, message: string) => void;
}

const Ctx = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [role, setRoleState] = useState<Role>(() => (localStorage.getItem("hub-role") as Role) || "editor");
  const [reviewer, setReviewerState] = useState(() => localStorage.getItem("hub-reviewer") || "");
  const [toasts, setToasts] = useState<Toast[]>([]);

  const setRole = useCallback((next: Role) => {
    setApiRole(next);
    setRoleState(next);
  }, []);
  const setReviewer = useCallback((name: string) => {
    localStorage.setItem("hub-reviewer", name);
    setReviewerState(name);
  }, []);
  const dismiss = (id: number) => setToasts((list) => list.filter((t) => t.id !== id));
  const notify = useCallback((kind: Kind, message: string) => {
    const id = Date.now() + Math.random();
    setToasts((list) => [...list, { id, kind, message }]);
    window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), kind === "error" ? 8000 : 4000);
  }, []);

  const value = useMemo(() => ({ role, setRole, reviewer, setReviewer, notify }), [role, setRole, reviewer, setReviewer, notify]);
  const icon = { success: <CheckCircle2 size={18} className="text-emerald-600" />, error: <XCircle size={18} className="text-alert-600" />, info: <Info size={18} className="text-ink-500" /> };

  return (
    <Ctx.Provider value={value}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} role={t.kind === "error" ? "alert" : "status"} className="panel flex items-start gap-3 p-3 text-sm shadow-lg">
            {icon[t.kind]}
            <p className="flex-1 text-ink-800">{t.message}</p>
            <button onClick={() => dismiss(t.id)} aria-label="Dismiss" className="text-ink-300 hover:text-ink-700"><X size={16} /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useApp(): AppState {
  const value = useContext(Ctx);
  if (!value) throw new Error("useApp must be used inside AppProvider");
  return value;
}
