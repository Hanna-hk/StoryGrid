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
  const [over, setOver] = useState(false);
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

  const field = (id: string, label: string, control: JSX.Element) => (
    <label className="block text-sm font-bold uppercase" htmlFor={id}>{label}{control}</label>
  );

  return (
    <div className="fixed inset-0 z-40 overflow-y-auto bg-white" role="dialog" aria-modal="true" aria-labelledby="new-title">
      <form onSubmit={submit} className="mx-auto max-w-5xl px-5 py-12">
        <button type="button" onClick={onClose} aria-label="Close" className="fixed right-6 top-6 hover:text-accent-500"><X size={32} /></button>
        <h2 id="new-title" className="text-center font-display text-5xl md:text-7xl">What are we publishing?</h2>
        <button
          type="button"
          onClick={() => input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
          className={`mt-10 flex min-h-64 w-full flex-col items-center justify-center gap-3 p-8 transition duration-300 ${over ? "scale-[1.02] bg-accent-500 text-white" : "bg-ink-50 hover:bg-ink-100"}`}
        >
          <Upload size={44} className={over ? "animate-bounce" : "text-accent-500"} />
          <span className="font-display text-3xl">Drop your PDF here, or click to browse</span>
          <span className="text-sm">PDF (scans work too), IDML, text files and photos. Up to 40 files.</span>
        </button>
        <input ref={input} type="file" multiple accept={ACCEPT} className="hidden" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
        <ul>
          {files.map((file, index) => (
            <li key={index} className="page-enter flex items-center gap-4 border-b border-ink-200 py-3">
              <b className="w-14 uppercase text-accent-500">{file.name.split(".").pop()}</b>
              <span className="min-w-0 flex-1 truncate font-display text-xl">{file.name}</span>
              <span className="text-sm text-ink-500">{(file.size / 1024).toFixed(0)} KB</span>
              <button type="button" aria-label={`Remove ${file.name}`} onClick={() => setFiles(files.filter((_, i) => i !== index))}><X size={18} /></button>
            </li>
          ))}
        </ul>
        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {field("ne-title", "Issue title", <input id="ne-title" className="field" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />)}
          {field("ne-project", "Project", <select id="ne-project" className="field" value={projectId} onChange={(e) => setProjectId(e.target.value)}>{projects.data?.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.brand_name})</option>)}</select>)}
          {field("ne-issue", "Issue label", <input id="ne-issue" className="field" required maxLength={80} placeholder="Issue 14, Winter 2026" value={issue} onChange={(e) => setIssue(e.target.value)} />)}
          {field("ne-date", "Publish date", <input id="ne-date" type="date" className="field" required value={date} onChange={(e) => setDate(e.target.value)} />)}
          {field("ne-template", "Template", <select id="ne-template" className="field" value={templateId} onChange={(e) => setTemplateId(e.target.value)}>{templates.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>)}
        </div>
        {error && <p role="alert" className="mt-6 bg-alert-100 p-4 text-alert-700">{error}</p>}
        <div className="mt-10 flex justify-center gap-3">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy && <Loader2 size={16} className="animate-spin" />} {busy ? "Uploading" : "Create edition"}</button>
        </div>
      </form>
    </div>
  );
}
