import { Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import NewEditionModal from "../components/NewEditionModal";
import { Empty, ErrorNote, PageHeader, Spinner, StatusBadge, fmtDate } from "../components/ui";
import { useLoad } from "../hooks";
import { STATUS_LABEL, Status } from "../types";

const ORDER: Status[] = ["draft", "in_review", "changes_requested", "approved", "distributed"];

export default function Dashboard() {
  const { data, loading, error, reload } = useLoad(api.dashboard, []);
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader title="Dashboard" subtitle="Where every issue stands." actions={<button className="btn-primary" onClick={() => setCreating(true)}><Plus size={16} /> New edition</button>} />
      {loading && !data ? <Spinner /> : error || !data ? <ErrorNote message={error ?? "No data."} onRetry={reload} /> : (
        <div className="space-y-8 p-8">
          <dl className="grid gap-px border border-ink-200 bg-ink-200 sm:grid-cols-3 xl:grid-cols-6">
            <div className="bg-white p-5"><dt className="kicker">All issues</dt><dd className="mt-3 font-display text-5xl">{data.total}</dd></div>
            {ORDER.map((s) => (
              <div key={s} className="bg-white p-5"><dt className="kicker">{STATUS_LABEL[s]}</dt><dd className="mt-3 font-display text-5xl">{data.counts[s] ?? 0}</dd></div>
            ))}
          </dl>
          {data.stale > 0 && (
            <p className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">{data.stale} issue(s) have outputs older than their content. Open them and regenerate.</p>
          )}
          <section>
            <h2 className="kicker mb-3">Recent issues</h2>
            {data.recent.length === 0 ? (
              <Empty title="No issues yet" body="Upload a layout file and images to create your first edition." action={<button className="btn-primary" onClick={() => setCreating(true)}>New edition</button>} />
            ) : (
              <ul className="panel divide-y divide-ink-100">
                {data.recent.map((e) => (
                  <li key={e.id}>
                    <Link to={`/editions/${e.id}`} className="flex items-center justify-between gap-4 px-4 py-3 hover:bg-ink-50">
                      <div className="min-w-0">
                        <p className="truncate font-medium">{e.title}</p>
                        <p className="text-xs text-ink-500">{e.brand_name}, {e.issue_label}, {fmtDate(e.publish_date)}</p>
                      </div>
                      <StatusBadge status={e.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
      {creating && <NewEditionModal onClose={() => setCreating(false)} />}
    </>
  );
}
