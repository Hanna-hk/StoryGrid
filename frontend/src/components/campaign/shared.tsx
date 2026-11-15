import { Check, Copy, Instagram, Linkedin, Loader2, Music2, Twitter } from "lucide-react";
import { ReactNode, useState } from "react";
import { errorMessage } from "../../api";
import { useApp } from "../../context";
import type { Campaign, SocialChannel } from "../../types";

export const PLATFORM: Record<SocialChannel, { label: string; icon: typeof Instagram; color: string }> = {
  instagram: { label: "Instagram", icon: Instagram, color: "border-ink-900 text-ink-900" },
  linkedin: { label: "LinkedIn", icon: Linkedin, color: "border-ink-900 text-ink-900" },
  x: { label: "X", icon: Twitter, color: "border-ink-900 text-ink-900" },
  tiktok: { label: "TikTok", icon: Music2, color: "border-ink-900 text-ink-900" },
};

export function PlatformBadge({ channel }: { channel: SocialChannel }) {
  const { label, icon: Icon, color } = PLATFORM[channel];
  return (
    <span className={`inline-flex items-center gap-1.5 border px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider ${color}`}>
      <Icon size={12} /> {label}
    </span>
  );
}

export function CopyText({ text, label = "Copy text" }: { text: string; label?: string }) {
  const { notify } = useApp();
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="btn-secondary"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          window.setTimeout(() => setDone(false), 1600);
        } catch {
          notify("error", "Your browser blocked clipboard access.");
        }
      }}
    >
      {done ? <Check size={14} /> : <Copy size={14} />} {done ? "Copied" : label}
    </button>
  );
}

export function ProgressPanel({ campaign }: { campaign: Campaign }) {
  return (
    <div className="panel mx-auto max-w-xl p-6 text-center" role="status">
      <Loader2 className="mx-auto animate-spin text-accent-600" size={28} />
      <p className="mt-3 font-medium">{campaign.progress_note || "Working"}</p>
      <div className="mt-4 h-2 overflow-hidden rounded-full bg-ink-100">
        <div className="h-full rounded-full bg-accent-500 transition-all" style={{ width: `${Math.max(4, campaign.progress)}%` }} />
      </div>
      <p className="mt-3 text-xs text-ink-500">
        A 30-page magazine takes about a minute. You can leave this page; the work continues on the server.
      </p>
    </div>
  );
}

/** Wraps an API call that returns the updated campaign: busy flag, error toast, success toast. */
export function useCampaignAction(onChange: (c: Campaign) => void) {
  const { notify } = useApp();
  const [busy, setBusy] = useState<string | null>(null);
  async function run(key: string, call: () => Promise<Campaign>, success?: string) {
    setBusy(key);
    try {
      const updated = await call();
      onChange(updated);
      if (success && !updated.busy) notify("success", success);
      return updated;
    } catch (err) {
      notify("error", errorMessage(err));
      return null;
    } finally {
      setBusy(null);
    }
  }
  return { busy, run };
}

export function StepHeader({ title, children, actions }: { title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="max-w-2xl">
        <h2 className="font-display text-xl text-ink-900">{title}</h2>
        {children && <div className="mt-1 text-sm text-ink-500">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

const LANG: Record<string, string> = { de: "German", en: "English", fr: "French", es: "Spanish", nl: "Dutch", it: "Italian" };
export const languageName = (code: string) => LANG[code] ?? code.toUpperCase();
