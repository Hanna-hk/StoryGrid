import { ArrowRight, Check, ImageIcon, Loader2, Pencil, RefreshCw, RotateCcw, Wand2, X } from "lucide-react";
import { useState } from "react";
import { api } from "../../api";
import type { Campaign, PostIdea } from "../../types";
import { AiBanner } from "./StartStep";
import { StepHeader, languageName, useCampaignAction } from "./shared";

const SOURCE_LABEL: Record<PostIdea["image_source"], string> = {
  article: "Photo from the article",
  generated: "AI-generated picture",
  page: "Magazine page",
};

export function ImageSourceBadge({ idea }: { idea: PostIdea }) {
  const style = idea.image_source === "article" ? "border-emerald-600 text-emerald-800" : idea.image_source === "generated" ? "border-accent-600 text-accent-700" : "border-ink-300 text-ink-700";
  return <span className={`border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider ${style}`}>{SOURCE_LABEL[idea.image_source]}</span>;
}

export function ImagePicker({ campaign, idea, onChange, onClose }: { campaign: Campaign; idea: PostIdea; onChange: (c: Campaign) => void; onClose: () => void }) {
  const { busy, run } = useCampaignAction(onChange);
  const [prompt, setPrompt] = useState(idea.image_prompt || `${idea.title}. ${idea.angle}`);
  const [showPages, setShowPages] = useState(false);
  const canGenerate = campaign.media.images !== "off";
  const otherPhotos = campaign.pages.flatMap((p) => p.photos.map((ph) => ({ ...ph, page: p.page_no }))).filter((ph) => !idea.article_photos.some((a) => a.path === ph.path));
  const pick = async (path: string) => {
    const updated = await run("pick", () => api.patchIdea(idea.id, { image_path: path }));
    if (updated) onClose();
  };
  const Tile = ({ path, url, label }: { path: string; url: string; label: string }) => (
    <li>
      <button disabled={busy !== null} onClick={() => pick(path)} className={`block w-full overflow-hidden rounded border-2 text-left ${path === idea.image_path ? "border-accent-500" : "border-transparent hover:border-ink-300"}`}>
        <img src={url} alt={label} loading="lazy" className="aspect-square w-full bg-ink-100 object-cover" />
        <span className="block truncate px-1 py-0.5 text-[11px] text-ink-500">{label}</span>
      </button>
    </li>
  );
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-ink-950/50 p-4" role="dialog" aria-modal="true" aria-label="Choose picture">
      <div className="panel max-h-[90vh] w-full max-w-4xl space-y-5 overflow-y-auto p-5 shadow-xl">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-lg">Picture for “{idea.title}”</h3>
          <button onClick={onClose} aria-label="Close" className="text-ink-500 hover:text-ink-900"><X size={20} /></button>
        </div>

        <section>
          <h4 className="label">Photos from this article ({idea.article_photos.length})</h4>
          {idea.article_photos.length === 0 ? (
            <p className="text-sm text-ink-500">No photos were found on the pages of this story. Generate one below, or pick a photo from another page.</p>
          ) : (
            <ul className="grid grid-cols-3 gap-3 sm:grid-cols-5">{idea.article_photos.map((ph) => <Tile key={ph.path} path={ph.path} url={ph.url} label={`Page ${ph.page}`} />)}</ul>
          )}
        </section>

        <section className="border border-ink-200 bg-ink-50 p-3">
          <h4 className="label flex items-center gap-1"><Wand2 size={13} /> Generate a new picture with AI</h4>
          {canGenerate ? (
            <>
              <textarea className="input h-20" value={prompt} onChange={(e) => setPrompt(e.target.value)} aria-label="Describe the picture" />
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <button className="btn-primary" disabled={busy !== null || !prompt.trim()} onClick={async () => { const c = await run("gen", () => api.generateIdeaImage(idea.id, prompt)); if (c) onClose(); }}>
                  {busy === "gen" ? <Loader2 size={14} className="animate-spin" /> : <Wand2 size={14} />} Generate & use
                </button>
                <span className="text-xs text-ink-500">Uses {campaign.media.images}{campaign.media.image_model ? ` (${campaign.media.image_model})` : ""}. Written in any language; it is translated to English first.</span>
              </div>
            </>
          ) : (
            <p className="text-sm text-ink-500">Image generation is switched off on the server (CONTENT_HUB_IMAGE_PROVIDER=off).</p>
          )}
          {idea.generated.length > 0 && (
            <ul className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-5">{idea.generated.map((g, i) => <Tile key={g.path} path={g.path} url={g.url} label={`Generated ${i + 1}`} />)}</ul>
          )}
        </section>

        {otherPhotos.length > 0 && (
          <section>
            <h4 className="label">Photos from other pages of the edition</h4>
            <ul className="grid grid-cols-4 gap-3 sm:grid-cols-6">{otherPhotos.map((ph) => <Tile key={ph.path} path={ph.path} url={ph.url} label={`Page ${ph.page}`} />)}</ul>
          </section>
        )}

        <section>
          <button className="text-xs text-ink-500 underline" onClick={() => setShowPages(!showPages)}>{showPages ? "Hide" : "Show"} whole magazine pages (shown as a printed page on your brand colour)</button>
          {showPages && (
            <ul className="mt-2 grid grid-cols-4 gap-3 sm:grid-cols-6">
              {campaign.pages.filter((p) => p.origin === "pdf" && p.image_path).map((p) => <Tile key={p.image_path!} path={p.image_path!} url={p.image_url!} label={`Page ${p.page_no}`} />)}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

function IdeaCard({ campaign, idea, onChange, disabled }: { campaign: Campaign; idea: PostIdea; onChange: (c: Campaign) => void; disabled: boolean }) {
  const { busy, run } = useCampaignAction(onChange);
  const [feedback, setFeedback] = useState("");
  const [showFeedback, setShowFeedback] = useState(false);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(idea.title);
  const [angle, setAngle] = useState(idea.angle);
  const [picking, setPicking] = useState(false);
  const rejected = idea.status === "rejected";
  const approved = idea.status === "approved";
  const off = disabled || busy !== null;

  return (
    <li className={`panel flex flex-col overflow-hidden transition ${rejected ? "opacity-50" : ""} ${approved ? "ring-2 ring-emerald-500" : ""}`}>
      <div className="relative">
        {idea.image_url ? (
          <img src={idea.image_url} alt="" className={`aspect-[4/3] w-full bg-ink-100 ${idea.image_mode === "page" ? "object-contain" : "object-cover"}`} />
        ) : (
          <div className="aspect-[4/3] w-full bg-ink-100" />
        )}
        <button disabled={off} onClick={() => setPicking(true)} className="btn-secondary absolute bottom-2 right-2 !px-2 !py-1 text-xs shadow"><ImageIcon size={13} /> Change picture</button>
        <span className="absolute left-2 top-2 rounded bg-white/90 px-1.5 py-0.5 text-[11px] text-ink-700">Idea {idea.position + 1} · p. {idea.pages.join(", ") || "–"}</span>
        <span className="absolute right-2 top-2"><ImageSourceBadge idea={idea} /></span>
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4">
        {editing ? (
          <>
            <input className="input font-medium" value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Idea title" />
            <textarea className="input h-24" value={angle} onChange={(e) => setAngle(e.target.value)} aria-label="Idea angle" />
            <div className="flex gap-2">
              <button className="btn-primary" disabled={off} onClick={async () => { await run("save", () => api.patchIdea(idea.id, { title, angle })); setEditing(false); }}>Save</button>
              <button className="btn-secondary" onClick={() => { setEditing(false); setTitle(idea.title); setAngle(idea.angle); }}>Cancel</button>
            </div>
          </>
        ) : (
          <>
            <h3 className="font-display text-lg leading-snug text-ink-900">{idea.title}</h3>
            <p className="text-sm text-ink-700">{idea.angle}</p>
            {idea.why && <p className="text-xs text-ink-500"><strong>Why:</strong> {idea.why}</p>}
            {idea.facts.length > 0 && (
              <details className="text-xs text-ink-700">
                <summary className="cursor-pointer text-ink-500">Facts the posts will use ({idea.facts.length})</summary>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">{idea.facts.map((f, i) => <li key={i}>{f}</li>)}</ul>
              </details>
            )}
          </>
        )}
        <div className="mt-auto flex flex-wrap gap-2 pt-2">
          <button className={approved ? "btn-primary !bg-emerald-600" : "btn-secondary"} disabled={off} onClick={() => run("status", () => api.patchIdea(idea.id, { status: approved ? "proposed" : "approved" }))}>
            <Check size={14} /> {approved ? "Approved" : "Approve"}
          </button>
          <button className="btn-secondary" disabled={off} onClick={() => run("status", () => api.patchIdea(idea.id, { status: rejected ? "proposed" : "rejected" }))}>
            {rejected ? <RotateCcw size={14} /> : <X size={14} />} {rejected ? "Restore" : "Drop"}
          </button>
          {!editing && <button className="btn-secondary" disabled={off} onClick={() => setEditing(true)} aria-label="Edit idea"><Pencil size={14} /></button>}
          <button className="btn-secondary" disabled={off} onClick={() => setShowFeedback(!showFeedback)}><RefreshCw size={14} /> Other idea</button>
        </div>
        {showFeedback && (
          <div className="space-y-2 rounded-md bg-ink-50 p-2">
            <input className="input" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Optional: what should be different? e.g. 'more about students'" aria-label="Feedback for this idea" />
            <button className="btn-primary" disabled={off} onClick={() => run("regen", () => api.regenerateIdea(idea.id, feedback))}>
              {busy === "regen" && <Loader2 size={14} className="animate-spin" />} Replace this idea
            </button>
          </div>
        )}
      </div>
      {picking && <ImagePicker campaign={campaign} idea={idea} onChange={onChange} onClose={() => setPicking(false)} />}
    </li>
  );
}

export default function IdeasStep({ campaign, onChange }: { campaign: Campaign; onChange: (c: Campaign) => void }) {
  const { busy, run } = useCampaignAction(onChange);
  const [feedback, setFeedback] = useState("");
  const [count, setCount] = useState<string>(campaign.requested_count ? String(campaign.requested_count) : "");
  const active = campaign.ideas.filter((i) => i.status !== "rejected");
  const scanned = campaign.pages.filter((p) => p.text_source === "ocr").length;
  const unreadable = campaign.pages.filter((p) => p.origin === "pdf" && p.text_source === "none").length;

  return (
    <div className="space-y-5">
      <StepHeader
        title={`The AI suggests ${campaign.ideas.length} post${campaign.ideas.length === 1 ? "" : "s"}`}
        actions={
          <button className="btn-primary" disabled={busy !== null || active.length === 0} onClick={() => run("approve", () => api.approveIdeas(campaign.id))}>
            {busy === "approve" ? <Loader2 size={16} className="animate-spin" /> : <ArrowRight size={16} />} Approve plan & create {active.length} post{active.length === 1 ? "" : "s"}
          </button>
        }
      >
        Read from {campaign.pages.length} page(s)/file(s){scanned ? `, ${scanned} scanned page(s) read with OCR` : ""}. Approve, drop, edit or swap ideas.
        Ideas you don't drop are approved when you continue.
      </StepHeader>
      <AiBanner campaign={campaign} />
      {campaign.source_language && campaign.source_language !== "en" && (
        <p className="rounded-md bg-accent-50 px-3 py-2 text-sm text-accent-700">
          Source language: {languageName(campaign.source_language)}. Everything below is translated to English
          {campaign.ai.enabled ? ` by ${campaign.ai.provider}` : campaign.translation.last_used ? ` with ${campaign.translation.last_used}` : ""}.
          Posts are only ever created in English.
        </p>
      )}
      {campaign.notice && <p className="whitespace-pre-line rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">{campaign.notice}</p>}
      {unreadable > 0 && !campaign.ai.enabled && (
        <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">{unreadable} page(s) had no readable text (usually covers or full-page photos). If a text page is listed, check the OCR setup in the README.</p>
      )}
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {campaign.ideas.map((idea) => (
          <IdeaCard key={`${idea.id}-${idea.version}`} campaign={campaign} idea={idea} onChange={onChange} disabled={busy !== null} />
        ))}
      </ul>
      <div className="panel space-y-3 p-4">
        <p className="text-sm font-medium">Not happy with the plan?</p>
        <div className="flex flex-wrap gap-2">
          <input className="input min-w-[16rem] flex-1" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="e.g. 'focus on student projects, skip the statistics'" aria-label="Feedback for all ideas" />
          <select className="input w-40" value={count} onChange={(e) => setCount(e.target.value)} aria-label="Number of ideas">
            <option value="">Same number</option>
            {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n} ideas</option>)}
          </select>
          <button className="btn-secondary" disabled={busy !== null} onClick={() => run("all", () => api.regenerateIdeas(campaign.id, feedback, count ? Number(count) : null))}>
            <RefreshCw size={14} /> Regenerate ideas (keeps approved ones)
          </button>
        </div>
      </div>
    </div>
  );
}
