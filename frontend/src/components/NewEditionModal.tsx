import { Loader2, Upload, X } from "lucide-react";
import { FormEvent, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage } from "../api";
import { useApp } from "../context";
import { useLoad } from "../hooks";

const ACCEPT = ".pdf,.idml,.indd,.txt,.md,.json,.jpg,.jpeg,.png,.tif,.tiff,.webp,.gif";

export default function NewEditionModal({ onClose }: { onClose: () => void }) {
  const { notify } = useApp();
  const navigate = useNavigate();
  const projects = useLoad(api.projects, []);
  const templates = useLoad(api.templates, []);
  const [projectId, setProjectId] = useState("");
  const [title, setTitle] = useState("");
  const [issue, setIssue] = useState("");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [templateId, setTemplateId] = useState("cover-story");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  const addFiles = (list: FileList | null) => {
    if (!list) return;
    // Copy now: the input is reset right after, which empties the live FileList before React runs the updater.
    const picked = Array.from(list);
    setFiles((current) => [...current, ...picked]);
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const project = projectId || String(projects.data?.[0]?.id ?? "");
    if (!project) return setError("Create a project in Settings first.");
    if (files.length === 0) return setError("Add a PDF, an IDML file, a text file or a photo.");
    const form = new FormData();
    form.append("project_id", project);
    form.append("title", title);
    form.append("issue_label", issue);
    form.append("publish_date", date);
    form.append("template_id", templateId);
    files.forEach((file) => form.append("files", file));
    setBusy(true);
    try {
      const edition = await api.upload(form);
      notify("success", `Created “${edition.title}”.`);
      navigate(`/editions/${edition.id}/campaign`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-ink-950/50 p-4" role="dialog" aria-modal="true" aria-labelledby="new-title">
      <form onSubmit={submit} className="panel max-h-[92vh] w-full max-w-xl overflow-y-auto p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="new-title" className="font-display text-xl">New edition: upload media</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="text-ink-500 hover:text-ink-900"><X size={20} /></button>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="label" htmlFor="ne-project">Project</label>
            <select id="ne-project" className="input" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              {projects.data?.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.brand_name})</option>)}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="label" htmlFor="ne-title">Issue title</label>
            <input id="ne-title" className="input" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="ne-issue">Issue label</label>
            <input id="ne-issue" className="input" required maxLength={80} placeholder="Issue 14, Winter 2026" value={issue} onChange={(e) => setIssue(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="ne-date">Publish date</label>
            <input id="ne-date" type="date" className="input" required value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
          <div className="sm:col-span-2">
            <label className="label" htmlFor="ne-template">Template</label>
            <select id="ne-template" className="input" value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
              {templates.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <p className="mt-1 text-xs text-ink-500">{templates.data?.find((t) => t.id === templateId)?.description}</p>
          </div>
          <div className="sm:col-span-2">
            <span className="label">Media to turn into posts</span>
            <button
              type="button"
              onClick={() => input.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => { e.preventDefault(); addFiles(e.dataTransfer.files); }}
              className="flex w-full flex-col items-center gap-1 rounded-md border-2 border-dashed border-ink-200 p-5 text-sm text-ink-500 hover:border-accent-500"
            >
              <Upload size={20} /> Drop files or click to browse
              <span className="text-xs">Magazines and brochures as PDF (scans work too), InDesign as IDML, text files, and photos (JPG, PNG, TIFF, WebP). Up to 40 files.</span>
            </button>
            <input ref={input} type="file" multiple accept={ACCEPT} className="hidden" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
            {files.length > 0 && (
              <ul className="mt-2 space-y-1 text-sm">
                {files.map((file, index) => (
                  <li key={index} className="flex items-center justify-between rounded bg-ink-50 px-2 py-1">
                    <span className="truncate">{file.name} <span className="text-ink-500">{(file.size / 1024).toFixed(0)} KB</span></span>
                    <button type="button" aria-label={`Remove ${file.name}`} onClick={() => setFiles(files.filter((_, i) => i !== index))} className="text-ink-500 hover:text-alert-700"><X size={14} /></button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        {error && <p role="alert" className="mt-4 rounded-md bg-alert-100 p-3 text-sm text-alert-700">{error}</p>}
        <div className="mt-6 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>
            {busy && <Loader2 size={16} className="animate-spin" />} Create edition
          </button>
        </div>
      </form>
    </div>
  );
}
