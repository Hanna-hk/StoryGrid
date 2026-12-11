import { NavLink, Outlet, useLocation } from "react-router-dom";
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
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 flex h-16 items-center gap-6 bg-white px-4 text-black shadow-[0_1px_6px_#0002] md:px-10">
        <Logo />
        <nav className="flex flex-1 justify-end gap-6 overflow-x-auto whitespace-nowrap" aria-label="Main">
          {NAV.map(({ to, label, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `border-b-2 py-1 text-sm font-semibold transition-colors ${isActive ? "border-accent-500" : "border-transparent hover:text-accent-500"}`}>
              {label}{to === "/calendar" && due > 0 && <sup className="ml-1" aria-label={`${due} posts due`}>{due}</sup>}
            </NavLink>
          ))}
        </nav>
        <details className="relative">
          <summary className="cursor-pointer list-none text-sm font-semibold">{reviewer || "Profile"} +</summary>
          <div className="absolute right-0 top-10 w-64 space-y-3 border border-black bg-white p-4 text-black">
            <label className="label">Acting as
              <select value={role} onChange={(e) => setRole(e.target.value as Role)} className="input">
                {(Object.keys(ROLE_LABEL) as Role[]).map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
              </select>
            </label>
            <label className="label">Your name
              <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Shown in the approval log" className="input" />
            </label>
          </div>
        </details>
      </header>
      <main><div key={pathname} className="page-enter"><Outlet /></div></main>
      <footer className="flex flex-wrap justify-between gap-8 bg-black px-8 py-12 text-sm font-bold text-white md:px-[11%]">
        <ul className="space-y-2">{NAV.map((n) => <li key={n.to}><NavLink to={n.to} className="hover:text-accent-500">{n.label}</NavLink></li>)}</ul>
        <Logo />
      </footer>
    </div>
  );
}
