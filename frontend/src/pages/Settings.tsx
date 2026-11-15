import { Loader2 } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api";
import { ErrorNote, PageHeader, Spinner } from "../components/ui";
import { useApp } from "../context";
import { useLoad } from "../hooks";
import { BrandInput } from "../types";

const BLANK: BrandInput = {
  name: "", primary_color: "#1B2230", secondary_color: "#E9EEF3", accent_color: "#0096C7", heading_font: "Georgia", body_font: "Arial", voice_notes: "", trademark: "",
};

function ColorField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <div>
      <label className="label">{label}</label>
      <div className="flex items-center gap-2">
        <input type="color" aria-label={`${label} picker`} value={value} onChange={(e) => onChange(e.target.value.toUpperCase())} className="h-9 w-12 cursor-pointer rounded border border-ink-200 bg-white p-0.5" />
        <input className="input" aria-label={`${label} hex`} value={value} onChange={(e) => onChange(e.target.value)} maxLength={7} />
      </div>
    </div>
  );
}

function BrandSection() {
  const { notify } = useApp();
  const brands = useLoad(api.brands, []);
  const [selected, setSelected] = useState<number | "new">("new");
  const [form, setForm] = useState<BrandInput>(BLANK);
  const [saving, setSaving] = useState(false);
  const logo = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!brands.data) return;
    if (selected === "new") return setForm(BLANK);
    const brand = brands.data.find((b) => b.id === selected);
    if (brand) setForm({ name: brand.name, primary_color: brand.primary_color, secondary_color: brand.secondary_color, accent_color: brand.accent_color, heading_font: brand.heading_font, body_font: brand.body_font, voice_notes: brand.voice_notes, trademark: brand.trademark ?? "" });
  }, [selected, brands.data]);

  useEffect(() => {
    if (brands.data?.length && selected === "new" && form.name === "") setSelected(brands.data[0].id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brands.data]);

  const set = (key: keyof BrandInput) => (value: string) => setForm((f) => ({ ...f, [key]: value }));
  const current = brands.data?.find((b) => b.id === selected);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      if (selected === "new") {
        const created = await api.createBrand(form);
        notify("success", `Created ${created.name}.`);
        setSelected(created.id);
      } else {
        await api.updateBrand(selected, form);
        notify("success", "Brand saved. Existing outputs are now marked out of date.");
      }
      brands.reload();
    } catch (err) {
      notify("error", errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function uploadLogo(file: File | undefined) {
    if (!file || selected === "new") return;
    try {
      await api.uploadLogo(selected, file);
      notify("success", "Logo updated.");
      brands.reload();
    } catch (err) {
      notify("error", errorMessage(err));
    }
  }

  if (brands.loading && !brands.data) return <Spinner />;
  if (brands.error) return <ErrorNote message={brands.error} onRetry={brands.reload} />;

  return (
    <section className="panel p-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="font-display text-lg">Brand kit</h2>
        <select aria-label="Select brand" className="input w-56" value={selected} onChange={(e) => setSelected(e.target.value === "new" ? "new" : Number(e.target.value))}>
          {brands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          <option value="new">New brand</option>
        </select>
      </div>
      <form onSubmit={save} className="grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-3"><label className="label" htmlFor="b-name">Brand name</label><input id="b-name" className="input" required maxLength={160} value={form.name} onChange={(e) => set("name")(e.target.value)} /></div>
        <ColorField label="Primary" value={form.primary_color} onChange={set("primary_color")} />
        <ColorField label="Secondary" value={form.secondary_color} onChange={set("secondary_color")} />
        <ColorField label="Accent" value={form.accent_color} onChange={set("accent_color")} />
        <div className="sm:col-span-3 grid gap-4 sm:grid-cols-2">
          <div><label className="label" htmlFor="b-hf">Heading font</label><input id="b-hf" className="input" required maxLength={80} value={form.heading_font} onChange={(e) => set("heading_font")(e.target.value)} /></div>
          <div><label className="label" htmlFor="b-bf">Body font</label><input id="b-bf" className="input" required maxLength={80} value={form.body_font} onChange={(e) => set("body_font")(e.target.value)} /></div>
        </div>
        <div className="sm:col-span-3">
          <label className="label" htmlFor="b-tm">Trademark line on every social post</label>
          <input id="b-tm" className="input" maxLength={160} placeholder={`${form.name || "Brand"}™`} value={form.trademark} onChange={(e) => set("trademark")(e.target.value)} />
          <p className="mt-1 text-xs text-ink-500">Stamped bottom-right on every image and video frame, next to the logo. Empty = brand name + ™. Use ® only for registered marks.</p>
        </div>
        <div className="sm:col-span-3"><label className="label" htmlFor="b-voice">Voice notes</label><textarea id="b-voice" className="input h-20" maxLength={500} value={form.voice_notes} onChange={(e) => set("voice_notes")(e.target.value)} /></div>
        <div className="sm:col-span-3 flex flex-wrap items-center gap-3">
          <button className="btn-primary" disabled={saving}>{saving && <Loader2 size={14} className="animate-spin" />} {selected === "new" ? "Create brand" : "Save brand"}</button>
          {selected !== "new" && (
            <>
              <button type="button" className="btn-secondary" onClick={() => logo.current?.click()}>Upload logo</button>
              <input ref={logo} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { uploadLogo(e.target.files?.[0]); e.target.value = ""; }} />
              {current?.logo_url && <img src={current.logo_url} alt="Current logo" className="h-9 rounded bg-ink-100 p-1" />}
            </>
          )}
        </div>
        <p className="sm:col-span-3 text-xs text-ink-500">The fonts are used in newsletters. Print proofs and social cards use an installed serif and sans so they always render.</p>
      </form>
    </section>
  );
}

function ProjectSection() {
  const { notify } = useApp();
  const brands = useLoad(api.brands, []);
  const projects = useLoad(api.projects, []);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [brandId, setBrandId] = useState("");

  async function create(event: FormEvent) {
    event.preventDefault();
    const brand = brandId || String(brands.data?.[0]?.id ?? "");
    if (!brand) return notify("error", "Create a brand first.");
    try {
      await api.createProject({ brand_id: Number(brand), name, description });
      notify("success", `Created ${name}.`);
      setName("");
      setDescription("");
      projects.reload();
    } catch (err) {
      notify("error", errorMessage(err));
    }
  }

  return (
    <section className="panel p-6">
      <h2 className="mb-4 font-display text-lg">Projects</h2>
      <ul className="mb-5 divide-y divide-ink-100 text-sm">
        {projects.data?.map((p) => (
          <li key={p.id} className="py-2"><span className="font-medium">{p.name}</span> <span className="text-ink-500">({p.brand_name})</span>{p.description && <p className="text-xs text-ink-500">{p.description}</p>}</li>
        ))}
      </ul>
      <form onSubmit={create} className="grid gap-3 sm:grid-cols-3">
        <div><label className="label" htmlFor="p-name">Project name</label><input id="p-name" className="input" required maxLength={160} value={name} onChange={(e) => setName(e.target.value)} /></div>
        <div><label className="label" htmlFor="p-brand">Brand</label><select id="p-brand" className="input" value={brandId} onChange={(e) => setBrandId(e.target.value)}>{brands.data?.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select></div>
        <div><label className="label" htmlFor="p-desc">Description</label><input id="p-desc" className="input" maxLength={1000} value={description} onChange={(e) => setDescription(e.target.value)} /></div>
        <div className="sm:col-span-3"><button className="btn-primary">Add project</button></div>
      </form>
    </section>
  );
}

function AiSection() {
  const status = useLoad(api.aiStatus, []);
  if (!status.data) return null;
  const s = status.data;
  return (
    <section className="panel p-6">
      <h2 className="mb-2 font-display text-lg">AI engine</h2>
      {s.enabled ? (
        <p className="text-sm text-emerald-800">Connected: {s.provider} · {s.model}. Reads page images, translates to English and writes the posts.</p>
      ) : (
        <p className="text-sm text-amber-900">{s.note}</p>
      )}
      {s.translation && <p className="mt-2 text-sm">Translation to English: {s.translation.order.join(" → ")}</p>}
      {s.media && <p className="mt-1 text-sm">New pictures: {s.media.images}{s.media.image_model ? ` (${s.media.image_model})` : ""} · Video: {s.media.video}</p>}
      <p className="mt-2 text-xs text-ink-500">Keys are set on the server (environment variables), never in the browser. See the README.</p>
    </section>
  );
}

export default function Settings() {
  return (
    <>
      <PageHeader title="Settings" subtitle="AI engine, brand kits and projects." />
      <div className="mx-auto max-w-3xl space-y-6 p-8">
        <AiSection />
        <BrandSection />
        <ProjectSection />
      </div>
    </>
  );
}
