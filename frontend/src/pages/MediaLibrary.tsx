import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ColorSpaceBadge, Empty, ErrorNote, PageHeader, Spinner } from "../components/ui";
import { useLoad } from "../hooks";

export default function MediaLibrary() {
  const { data, loading, error, reload } = useLoad(() => api.assets("image"), []);
  const [cmykOnly, setCmykOnly] = useState(false);
  const items = (data ?? []).filter((a) => !cmykOnly || a.color_space === "CMYK");
  return (
    <>
      <PageHeader title="Media library" subtitle="Every uploaded image, with its source color space." actions={
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={cmykOnly} onChange={(e) => setCmykOnly(e.target.checked)} /> CMYK only</label>
      } />
      <div className="p-8">
        {loading && !data ? <Spinner /> : error ? <ErrorNote message={error} onRetry={reload} /> : items.length === 0 ? (
          <Empty title="No images" body={cmykOnly ? "No CMYK images have been uploaded." : "Images appear here after you upload them to an edition."} />
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {items.map((a) => (
              <li key={a.id} className="panel overflow-hidden">
                <img src={a.web_url ?? a.url} alt={a.filename} loading="lazy" className="aspect-[4/3] w-full object-cover" />
                <div className="space-y-1 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2"><span className="truncate font-medium text-ink-900" title={a.filename}>{a.filename}</span><ColorSpaceBadge space={a.color_space} /></div>
                  <p className="text-ink-500">{a.width}×{a.height}px</p>
                  <p><Link to={`/editions/${a.edition_id}`} className="text-accent-700 hover:underline">{a.edition_title}</Link> <span className="text-ink-500">({a.issue_label})</span></p>
                  <a href={a.url} download className="text-ink-500 hover:text-ink-900">Download original</a>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
