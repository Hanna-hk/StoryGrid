import { AlertTriangle, Check, Copy, Download, Loader2, Monitor, RefreshCw, Smartphone } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../api";
import { useApp } from "../context";
import { CHANNELS, Channel, EditionDetail, Output } from "../types";
import { fmtDateTime } from "./ui";

function CopyButton({ text, label = "Copy text" }: { text: string; label?: string }) {
  const { notify } = useApp();
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      window.setTimeout(() => setDone(false), 1800);
    } catch {
      notify("error", "Your browser blocked clipboard access.");
    }
  }
  return (
    <button className="btn-secondary" onClick={copy}>
      {done ? <Check size={14} /> : <Copy size={14} />} {done ? "Copied" : label}
    </button>
  );
}

function PrintView({ output }: { output: Output }) {
  const log: string[] = output.meta.log ?? [];
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-medium">{output.meta.standard}</span>
        <span className="text-ink-500">{output.meta.pages} page(s)</span>
        {output.meta.cmyk_images > 0 && (
          <span className="inline-flex items-center gap-1 rounded bg-alert-100 px-2 py-0.5 text-xs font-medium text-alert-700"><AlertTriangle size={12} /> {output.meta.cmyk_images} CMYK image(s)</span>
        )}
        {output.file_url && (
          <a className="btn-secondary ml-auto" href={output.file_url} download><Download size={14} /> Download PDF</a>
        )}
      </div>
      {output.file_url && <iframe title="Print PDF preview" src={`${output.file_url}#view=FitH`} className="h-[520px] w-full rounded-md border border-ink-200 bg-ink-100" />}
      <div>
        <p className="label">Preflight log (simulated)</p>
        <pre className="max-h-44 overflow-auto rounded-md bg-ink-900 p-3 text-xs leading-5 text-ink-200">{log.join("\n")}</pre>
      </div>
    </div>
  );
}

function NewsletterView({ output }: { output: Output }) {
  const [mobile, setMobile] = useState(false);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <div className="rounded-md border border-ink-200 p-0.5" role="group" aria-label="Preview width">
          <button onClick={() => setMobile(false)} aria-pressed={!mobile} className={`rounded px-2 py-1 ${!mobile ? "bg-ink-900 text-white" : "text-ink-700"}`}><Monitor size={14} /></button>
          <button onClick={() => setMobile(true)} aria-pressed={mobile} className={`rounded px-2 py-1 ${mobile ? "bg-ink-900 text-white" : "text-ink-700"}`}><Smartphone size={14} /></button>
        </div>
        <span className="text-ink-500">Subject: {output.meta.subject}</span>
        <div className="ml-auto flex gap-2">
          <CopyButton text={output.html ?? ""} label="Copy HTML" />
          <CopyButton text={output.copy_text} label="Copy plain text" />
        </div>
      </div>
      {output.meta.truncated && <p className="text-xs text-ink-500">News brief: {output.meta.paragraphs_included} of {output.meta.paragraphs_total} paragraphs included.</p>}
      <div className="flex justify-center rounded-md bg-ink-100 p-3">
        <iframe title="Newsletter preview" sandbox="" srcDoc={output.html ?? ""} style={{ width: mobile ? 375 : "100%" }} className="h-[560px] max-w-full rounded bg-white" />
      </div>
    </div>
  );
}

function SocialView({ output }: { output: Output }) {
  const limit: number = output.meta.character_limit;
  const over = output.meta.characters > limit;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-500">
        <span>{output.meta.width}×{output.meta.height}px, {output.meta.format}</span>
        {output.file_url && <a className="btn-secondary ml-auto" href={output.file_url} download><Download size={14} /> Download card</a>}
      </div>
      <div className="flex justify-center rounded-md bg-ink-100 p-4">
        {output.file_url && <img src={output.file_url} alt={`${output.channel} card`} className="max-h-[480px] max-w-full rounded shadow" />}
      </div>
      <div>
        <div className="mb-1 flex items-center justify-between">
          <span className="label mb-0">Caption</span>
          <span className={`text-xs ${over ? "text-alert-700" : "text-ink-500"}`}>{output.meta.characters} / {limit}</span>
        </div>
        <textarea readOnly value={output.copy_text} className="input h-32 resize-none" aria-label="Caption text" />
        <div className="mt-2"><CopyButton text={output.copy_text} label="Copy caption" /></div>
      </div>
    </div>
  );
}

export default function OutputPanel({ edition, onChange }: { edition: EditionDetail; onChange: (e: EditionDetail) => void }) {
  const { notify } = useApp();
  const [tab, setTab] = useState<Channel>("print");
  const [busy, setBusy] = useState<Channel | "all" | null>(null);
  const locked = edition.status === "distributed";
  const output = edition.outputs.find((o) => o.channel === tab);

  async function generate(channels: Channel[], key: Channel | "all") {
    setBusy(key);
    try {
      onChange(await api.generate(edition.id, channels));
      notify("success", channels.length > 1 ? "All channels generated." : `${CHANNELS.find((c) => c.id === channels[0])?.label} generated.`);
    } catch (err) {
      notify("error", errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-ink-200 bg-white px-6 py-3">
        <h2 className="text-sm font-medium text-ink-900">Channel previews</h2>
        <button className="btn-primary" disabled={busy !== null || locked} onClick={() => generate(CHANNELS.map((c) => c.id), "all")}>
          {busy === "all" ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Generate all
        </button>
      </div>
      {edition.stale && (
        <div role="status" className="flex items-center gap-2 border-b border-amber-200 bg-amber-50 px-6 py-2 text-sm text-amber-900">
          <AlertTriangle size={16} /> Outputs are older than the latest content or brand changes. Regenerate before approval.
        </div>
      )}
      <div role="tablist" className="flex gap-1 border-b border-ink-200 bg-white px-4">
        {CHANNELS.map((c) => {
          const exists = edition.outputs.some((o) => o.channel === c.id);
          return (
            <button key={c.id} role="tab" aria-selected={tab === c.id} onClick={() => setTab(c.id)} className={`relative px-3 py-2.5 text-sm ${tab === c.id ? "font-medium text-ink-900 after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:bg-accent-500" : "text-ink-500 hover:text-ink-800"}`}>
              {c.label} {exists && <span className="ml-0.5 inline-block h-1.5 w-1.5 rounded-full bg-accent-500" aria-label="generated" />}
            </button>
          );
        })}
      </div>
      <div className="flex-1 overflow-y-auto p-6" role="tabpanel">
        {!output ? (
          <div className="mx-auto mt-10 max-w-sm text-center">
            <p className="font-medium">Not generated yet</p>
            <p className="mt-1 text-sm text-ink-500">Build the {CHANNELS.find((c) => c.id === tab)?.label} output from the source layout and the {edition.template_id.replace("-", " ")} template.</p>
            <button className="btn-primary mt-4" disabled={busy !== null || locked} onClick={() => generate([tab], tab)}>
              {busy === tab && <Loader2 size={14} className="animate-spin" />} Generate
            </button>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex items-center justify-between text-xs text-ink-500">
              <span>Generated {fmtDateTime(output.created_at)}</span>
              <button className="btn-secondary" disabled={busy !== null || locked} onClick={() => generate([tab], tab)}>
                {busy === tab ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Regenerate
              </button>
            </div>
            {tab === "print" && <PrintView output={output} />}
            {tab === "newsletter" && <NewsletterView output={output} />}
            {(tab === "instagram" || tab === "linkedin" || tab === "x") && <SocialView output={output} />}
          </div>
        )}
      </div>
    </div>
  );
}
