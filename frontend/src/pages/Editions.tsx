import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import NewEditionModal from "../components/NewEditionModal";
import { Empty, ErrorNote, PageHeader, Spinner, StatusBadge, fmtDate } from "../components/ui";
import { useApp } from "../context";
import { useLoad } from "../hooks";
import { STATUS_LABEL, Status } from "../types";

export default function Editions() {
  const { notify } = useApp();
  const [status, setStatus] = useState("");
  const [projectId, setProjectId] = useState("");
  const [creating, setCreating] = useState(false);
  const projects = useLoad(api.projects, []);
  const { data, loading, error, reload } = useLoad(
    () => api.editions({ status: status || undefined, project_id: projectId ? Number(projectId) : undefined }),
    [status, projectId],
  );

  async function remove(id: number, title: string) {
    if (!window.confirm(`Delete “${title}” and all of its files? This cannot be undone.`)) return;
    try {
      await api.remove(id);
      notify("success", `Deleted “${title}”.`);
      reload();
    } catch (err) {
      notify("error", errorMessage(err));
    }
  }

  return (
    <>
      <PageHeader title="Editions" subtitle="Every issue across your projects." actions={<button className="btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> New edition</button>} />
      <div className="space-y-4 p-8">
        <div className="flex flex-wrap gap-3">
          <div>
            <label className="label" htmlFor="f-project">Project</label>
            <select id="f-project" className="input w-56" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">All projects</option>
              {projects.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="f-status">Status</label>
            <select id="f-status" className="input w-48" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Any status</option>
              {(Object.keys(STATUS_LABEL) as Status[]).map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
            </select>
          </div>
        </div>
        {loading && !data ? <Spinner /> : error || !data ? <ErrorNote message={error ?? "No data."} onRetry={reload} /> : data.length === 0 ? (
          <Empty title="Nothing matches" body="Create an edition, or clear the filters." action={<button className="btn-primary" onClick={() => setCreating(true)}>New edition</button>} />
        ) : (
          <div className="panel overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-ink-200 text-xs text-ink-500">
                <tr><th className="px-4 py-2 font-medium">Title</th><th className="px-4 py-2 font-medium">Issue</th><th className="px-4 py-2 font-medium">Publish date</th><th className="px-4 py-2 font-medium">Social</th><th className="px-4 py-2 font-medium">Status</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-ink-100">
                {data.map((e) => (
                  <tr key={e.id} className="hover:bg-ink-50">
                    <td className="px-4 py-3"><Link to={`/editions/${e.id}`} className="font-medium text-ink-900 hover:text-accent-700">{e.title}</Link><p className="text-xs text-ink-500">{e.project_name}, {e.brand_name}</p></td>
                    <td className="px-4 py-3">{e.issue_label}</td>
                    <td className="px-4 py-3">{fmtDate(e.publish_date)}</td>
                    <td className="px-4 py-3"><Link to={`/editions/${e.id}/campaign`} className="text-accent-700 hover:underline">Social campaign</Link></td>
                    <td className="px-4 py-3"><StatusBadge status={e.status} /></td>
                    <td className="px-4 py-3 text-right">
                      {e.status !== "distributed" && <button className="text-ink-300 hover:text-alert-700" aria-label={`Delete ${e.title}`} onClick={() => remove(e.id, e.title)}><Trash2 size={16} /></button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {creating && <NewEditionModal onClose={() => setCreating(false)} />}
    </>
  );
}
