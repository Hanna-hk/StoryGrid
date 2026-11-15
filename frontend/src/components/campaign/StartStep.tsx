import { Bot, Loader2, Sparkles } from "lucide-react";
import { useState } from "react";
import { api } from "../../api";
import type { Campaign, SocialChannel } from "../../types";
import { SOCIAL_CHANNELS } from "../../types";
import { PlatformBadge, StepHeader, useCampaignAction } from "./shared";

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
    <div className="mx-auto max-w-2xl space-y-5">
      <StepHeader title="What should we post from this edition?">
        The AI reads every page, finds the stories worth posting, translates them to English and proposes a plan. Nothing is
        generated until you approve the plan.
      </StepHeader>
      <AiBanner campaign={campaign} />
      <div className="panel space-y-5 p-6">
        <fieldset>
          <legend className="label">How many posts?</legend>
          <div className="flex flex-wrap items-center gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input type="radio" checked={auto} onChange={() => setAuto(true)} /> Let the AI decide what is worth posting
            </label>
            <label className="flex items-center gap-2">
              <input type="radio" checked={!auto} onChange={() => setAuto(false)} /> Exactly
              <input type="number" min={1} max={12} value={count} disabled={auto} onChange={(e) => setCount(Math.max(1, Math.min(12, Number(e.target.value))))} className="input w-20" aria-label="Number of posts" />
              posts
            </label>
          </div>
        </fieldset>
        <fieldset>
          <legend className="label">Platforms</legend>
          <div className="flex flex-wrap gap-3">
            {SOCIAL_CHANNELS.map((c) => (
              <label key={c.id} className={`flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-sm ${channels.includes(c.id) ? "border-accent-500 bg-accent-50" : "border-ink-200"}`}>
                <input type="checkbox" checked={channels.includes(c.id)} onChange={() => toggle(c.id)} />
                <PlatformBadge channel={c.id} />
              </label>
            ))}
          </div>
          <p className="mt-2 text-xs text-ink-500">Each platform gets its own image size and caption: Instagram 4:5, LinkedIn 1:1, X 16:9, TikTok 9:16 video.</p>
        </fieldset>
        <button
          className="btn-primary"
          disabled={busy !== null || channels.length === 0}
          onClick={() => run("analyze", () => api.analyze(campaign.edition_id, { count: auto ? null : count, channels }))}
        >
          {busy ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />} Read the media and propose posts
        </button>
      </div>
    </div>
  );
}
