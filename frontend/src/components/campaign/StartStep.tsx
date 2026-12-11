import { Bot, Loader2, Sparkles } from "lucide-react";
import { useState } from "react";
import { api } from "../../api";
import type { Campaign, SocialChannel } from "../../types";
import { SOCIAL_CHANNELS } from "../../types";
import { PlatformBadge, useCampaignAction } from "./shared";

export function AiBanner({ campaign }: { campaign: Campaign }) {
  if (campaign.ai.enabled) {
    return (
      <p className="flex items-center gap-2 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
        <Bot size={16} /> AI mode: {campaign.ai.provider} ({campaign.ai.model}). Reads page images, translates to English, writes native copy per platform. Pictures: {campaign.media.images}. Video: {campaign.media.video}.
      </p>
    );
  }
  return (
    <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
      <strong>Basic mode.</strong> {campaign.ai.note} Translation: {campaign.translation.order.join(" → ")}. Pictures: {campaign.media.images}.
    </p>
  );
}

export default function StartStep({ campaign, onChange }: { campaign: Campaign; onChange: (c: Campaign) => void }) {
  const [auto, setAuto] = useState(campaign.requested_count === null);
  const [count, setCount] = useState(campaign.requested_count ?? 5);
  const [channels, setChannels] = useState<SocialChannel[]>(campaign.channels);
  const { busy, run } = useCampaignAction(onChange);
  const toggle = (c: SocialChannel) => setChannels((list) => (list.includes(c) ? list.filter((x) => x !== c) : [...list, c]));

  return (
    <div className="mx-auto max-w-4xl space-y-12 py-8 text-center">
      <div>
        <h2 className="font-display text-4xl md:text-6xl">What should we post from this edition?</h2>
        <p className="mx-auto mt-4 max-w-xl text-lg">The AI reads every page, translates the best stories to English and proposes a plan. Nothing is generated until you approve it.</p>
      </div>
      <AiBanner campaign={campaign} />
      <fieldset>
        <legend className="mx-auto mb-4 font-display text-2xl">Where should it go?</legend>
        <div className="grid gap-0.5 sm:grid-cols-2 lg:grid-cols-4">
          {SOCIAL_CHANNELS.map((c) => (
            <label key={c.id} className={`flex h-32 cursor-pointer flex-col items-center justify-center gap-3 transition duration-300 hover:-translate-y-1 ${channels.includes(c.id) ? "bg-accent-50 shadow-[inset_0_-6px_0_#FF5A00]" : "bg-ink-50"}`}>
              <PlatformBadge channel={c.id} />
              <input type="checkbox" checked={channels.includes(c.id)} onChange={() => toggle(c.id)} />
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mx-auto mb-4 font-display text-2xl">How many posts?</legend>
        <div className="flex flex-wrap items-center justify-center gap-8">
          <label className="flex items-center gap-2"><input type="radio" checked={auto} onChange={() => setAuto(true)} /> Let the AI decide</label>
          <label className="flex items-center gap-2">
            <input type="radio" checked={!auto} onChange={() => setAuto(false)} /> Exactly
            <input type="number" min={1} max={12} value={count} disabled={auto} onChange={(e) => setCount(Math.max(1, Math.min(12, Number(e.target.value))))} className="field w-20 text-center" aria-label="Number of posts" />
          </label>
        </div>
      </fieldset>
      <button className="btn-primary" disabled={busy !== null || channels.length === 0} onClick={() => run("analyze", () => api.analyze(campaign.edition_id, { count: auto ? null : count, channels }))}>
        {busy ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />} Read the media and propose posts
      </button>
    </div>
  );
}
