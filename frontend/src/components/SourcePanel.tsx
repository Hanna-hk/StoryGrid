import { Loader2, Pencil } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../api";
import { useApp } from "../context";
import { Block, EditionDetail } from "../types";
import { ColorSpaceBadge } from "./ui";

const LABEL: Record<string, string> = {
  section: "Section", headline: "Headline", deck: "Deck", byline: "Byline", pullquote: "Pull quote", body: "Body", caption: "Caption",
};

function BlockView({ block, locked, onSave }: { block: Block; locked: boolean; onSave: (content: string) => Promise<void> }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(block.content);
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      await onSave(draft);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  }

  const display: Record<string, string> = {
    headline: "font-display text-4xl text-ink-900",
    deck: "text-xl leading-snug text-ink-700",
    byline: "kicker",
    section: "kicker text-accent-700",
    pullquote: "border-l-4 border-ink-900 pl-4 text-2xl font-semibold leading-snug tracking-tight text-ink-900",
    body: "text-base leading-7 text-ink-800",
    caption: "font-mono text-xs text-ink-500",
  };

  return (
    <div className="group relative">
      {editing ? (
        <div>
          <label className="label" htmlFor={`block-${block.id}`}>{LABEL[block.block_type] ?? block.block_type}</label>
          <textarea id={`block-${block.id}`} className="input min-h-[96px]" value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus />
          <div className="mt-2 flex gap-2">
            <button className="btn-primary" onClick={save} disabled={saving || !draft.trim()}>
              {saving && <Loader2 size={14} className="animate-spin" />} Save
            </button>
            <button className="btn-secondary" onClick={() => { setDraft(block.content); setEditing(false); }}>Cancel</button>
          </div>
        </div>
      ) : (
        <>
          <p className={display[block.block_type] ?? ""}>{block.content}</p>
          {!locked && (
            <button
              onClick={() => { setDraft(block.content); setEditing(true); }}
              aria-label={`Edit ${LABEL[block.block_type] ?? block.block_type}`}
              className="absolute -right-1 -top-1 rounded bg-white p-1 text-ink-500 opacity-0 shadow-sm ring-1 ring-ink-200 hover:text-accent-700 focus:opacity-100 group-hover:opacity-100"
            >
              <Pencil size={14} />
            </button>
          )}
        </>
      )}
    </div>
  );
}

export default function SourcePanel({ edition, onChange }: { edition: EditionDetail; onChange: (e: EditionDetail) => void }) {
  const { notify } = useApp();
  const locked = edition.status === "distributed";
  const images = edition.assets.filter((a) => a.kind === "image");
  const [templateBusy, setTemplateBusy] = useState(false);

  async function saveBlock(block: Block, content: string) {
    try {
      const previous = edition.status;
      const updated = await api.updateBlock(edition.id, block.id, content);
      onChange(updated);
      if (previous !== updated.status) notify("info", "Editing returned this issue to draft. Submit it again for review.");
    } catch (err) {
      notify("error", errorMessage(err));
      throw err;
    }
  }

  async function changeTemplate(templateId: string) {
    setTemplateBusy(true);
    try {
      onChange(await api.setTemplate(edition.id, templateId));
    } catch (err) {
      notify("error", errorMessage(err));
    } finally {
      setTemplateBusy(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-ink-200 bg-white px-6 py-3">
        <h2 className="text-sm font-medium text-ink-900">Source layout</h2>
        <div className="flex items-center gap-2">
          <label htmlFor="tpl" className="text-xs text-ink-500">Template</label>
          <select id="tpl" className="input w-40" value={edition.template_id} disabled={locked || templateBusy} onChange={(e) => changeTemplate(e.target.value)}>
            <option value="cover-story">Cover story</option>
            <option value="news-brief">News brief</option>
            <option value="interview">Interview</option>
          </select>
        </div>
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto p-6">
        {images.length > 0 && (
          <div className="grid grid-cols-2 gap-3">
            {images.map((image) => (
              <figure key={image.id} className="overflow-hidden rounded-lg border border-ink-200 bg-white">
                <img src={image.web_url ?? image.url} alt={image.filename} className="aspect-[4/3] w-full object-cover" />
                <figcaption className="flex items-center justify-between gap-2 p-2 text-xs">
                  <span className="truncate text-ink-700" title={image.filename}>{image.filename}</span>
                  <span className="flex shrink-0 items-center gap-2">
                    <span className="text-ink-500">{image.width}×{image.height}</span>
                    <ColorSpaceBadge space={image.color_space} />
                  </span>
                </figcaption>
              </figure>
            ))}
          </div>
        )}
        <article className="space-y-4">
          {edition.blocks.map((block) => (
            <BlockView key={`${block.id}-${block.updated_at}`} block={block} locked={locked} onSave={(content) => saveBlock(block, content)} />
          ))}
        </article>
        {locked && <p className="text-xs text-ink-500">This issue is scheduled and locked.</p>}
      </div>
    </div>
  );
}
