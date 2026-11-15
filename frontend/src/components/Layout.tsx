import { NavLink, Outlet } from "react-router-dom";
import { useApp } from "../context";
import { useReminders } from "../reminders";
import { ROLE_LABEL, Role } from "../types";
import Logo from "./Logo";

const NAV = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/editions", label: "Editions", end: false },
  { to: "/calendar", label: "Posting calendar", end: false },
  { to: "/media", label: "Media library", end: false },
  { to: "/settings", label: "Settings", end: false },
];

export default function Layout() {
  const { role, setRole, reviewer, setReviewer, notify } = useApp();
  const due = useReminders(notify);
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-ink-900 bg-white">
        <div className="border-b border-ink-900 px-5 py-6">
          <Logo />
        </div>
        <nav className="flex-1" aria-label="Main">
          <ol>
            {NAV.map(({ to, label, end }, index) => (
              <li key={to} className="border-b border-ink-100">
                <NavLink
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `flex items-baseline gap-3 px-5 py-3 text-sm transition-colors ${isActive ? "bg-ink-900 text-white" : "text-ink-900 hover:bg-ink-50"}`
                  }
                >
                  <span className="font-mono text-[11px] opacity-60">{String(index + 1).padStart(2, "0")}</span>
                  <span className="font-semibold tracking-tight">{label}</span>
                  {to === "/calendar" && due > 0 && (
                    <span className="ml-auto bg-accent-500 px-1.5 font-mono text-xs font-medium text-ink-950" aria-label={`${due} posts due`}>{due}</span>
                  )}
                </NavLink>
              </li>
            ))}
          </ol>
        </nav>
        <div className="space-y-4 border-t border-ink-900 p-5">
          <div>
            <label htmlFor="role" className="label">Acting as</label>
            <select id="role" value={role} onChange={(e) => setRole(e.target.value as Role)} className="input">
              {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                <option key={r} value={r}>{ROLE_LABEL[r]}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="reviewer" className="label">Your name</label>
            <input id="reviewer" value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Shown in the approval log" className="input" />
          </div>
        </div>
      </aside>
      <main className="min-w-0 flex-1 bg-white">
        <Outlet />
      </main>
    </div>
  );
}
