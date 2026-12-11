import { ArrowLeft, Megaphone } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import OutputPanel from "../components/OutputPanel";
import SourcePanel from "../components/SourcePanel";
import { ErrorNote, Spinner, StatusBadge, fmtDate } from "../components/ui";
import WorkflowBar from "../components/WorkflowBar";
import { useLoad } from "../hooks";

export default function Workspace() {
  const { id } = useParams();
  const editionId = Number(id);
  const { data: edition, setData, loading, error, reload } = useLoad(() => api.edition(editionId), [editionId]);

  if (loading && !edition) return <Spinner label="Opening issue" />;
  if (error || !edition) return <ErrorNote message={error ?? "Issue not found."} onRetry={reload} />;

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      <header className="flex items-center gap-4 border-b border-ink-200 bg-white px-6 py-3">
        <Link to="/editions" className="text-ink-500 hover:text-ink-900" aria-label="Back to editions"><ArrowLeft size={18} /></Link>
        <div className="min-w-0">
          <h1 className="truncate font-display text-lg">{edition.title}</h1>
          <p className="text-xs text-ink-500">{edition.brand_name}, {edition.project_name}, {edition.issue_label}, {fmtDate(edition.publish_date)}</p>
        </div>
        <div className="ml-auto flex items-center gap-3"><StatusBadge status={edition.status} /><Link to={`/editions/${edition.id}/campaign`} className="btn-primary"><Megaphone size={14} /> Social campaign</Link></div>
      </header>
      <WorkflowBar edition={edition} onChange={setData} />
      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-2">
        <div className="min-h-0 border-r border-ink-200 bg-ink-50"><SourcePanel edition={edition} onChange={setData} /></div>
        <div className="min-h-0 bg-ink-50"><OutputPanel edition={edition} onChange={setData} /></div>
      </div>
    </div>
  );
}
