import { AlertTriangle, ArrowLeft, Check, FileText, RotateCcw } from "lucide-react";
import { useEffect, useRef } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import IdeasStep from "../components/campaign/IdeasStep";
import PostsStep from "../components/campaign/PostsStep";
import { RemindersStep, ScheduleStep } from "../components/campaign/ScheduleStep";
import StartStep from "../components/campaign/StartStep";
import { ProgressPanel, useCampaignAction } from "../components/campaign/shared";
import { ErrorNote, Spinner } from "../components/ui";
import { useApp } from "../context";
import { useLoad } from "../hooks";
import type { Campaign as CampaignT, CampaignStage } from "../types";

// The 7 steps of the brief, grouped into the 5 screens of the app.
const STEPS: { stage: CampaignStage | "upload"; label: string; detail: string }[] = [
  { stage: "upload", label: "Media", detail: "1 · input" },
  { stage: "new", label: "Plan", detail: "2 · what to post" },
  { stage: "ideas", label: "Ideas", detail: "2 · approve topics" },
  { stage: "posts", label: "Posts", detail: "3–4 · review posts" },
  { stage: "schedule", label: "Schedule", detail: "5–6 · dates" },
  { stage: "scheduled", label: "Reminders", detail: "7 · saved" },
];
const ORDER: (CampaignStage | "upload")[] = STEPS.map((s) => s.stage);

function Stepper({ stage }: { stage: CampaignStage }) {
  const current = ORDER.indexOf(stage);
  return (
    <ol className="flex flex-wrap items-center gap-2 text-xs" aria-label="Progress">
      {STEPS.map((step, index) => (
        <li key={step.stage} className="flex items-center gap-2">
          <span className={`flex items-center gap-1.5 border px-3 py-1 ${index < current ? "border-ink-900 text-ink-900" : index === current ? "border-ink-900 bg-ink-900 text-white" : "border-ink-200 text-ink-300"}`} aria-current={index === current ? "step" : undefined}>
            {index < current && <Check size={12} />}
            <span className="font-medium">{step.label}</span>
            <span className="hidden opacity-70 xl:inline">{step.detail}</span>
          </span>
          {index < STEPS.length - 1 && <span className="h-px w-3 bg-ink-200" />}
        </li>
      ))}
    </ol>
  );
}

export default function Campaign() {
  const { id } = useParams();
  const editionId = Number(id);
  const { notify } = useApp();
  const { data: campaign, setData, loading, error, reload } = useLoad(() => api.campaignForEdition(editionId), [editionId]);
  const wasBusy = useRef(false);
  const { busy, run } = useCampaignAction(setData);

  // Poll while the AI works in the background.
  useEffect(() => {
    if (!campaign?.busy) {
      if (wasBusy.current && campaign) {
        if (campaign.error) notify("error", campaign.error);
        else notify("success", "Done.");
      }
      wasBusy.current = false;
      return;
    }
    wasBusy.current = true;
    const timer = window.setInterval(async () => {
      try {
        setData(await api.campaign(campaign.id));
      } catch {
        /* keep polling */
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [campaign?.busy, campaign?.id]);

  if (loading && !campaign) return <Spinner label="Opening campaign" />;
  if (error || !campaign) return <ErrorNote message={error ?? "Campaign not found."} onRetry={reload} />;
  const c: CampaignT = campaign;

  let body;
  if (c.busy) body = <ProgressPanel campaign={c} />;
  else if (c.stage === "new") body = <StartStep campaign={c} onChange={setData} />;
  else if (c.stage === "ideas") body = <IdeasStep campaign={c} onChange={setData} />;
  else if (c.stage === "posts") body = <PostsStep campaign={c} onChange={setData} />;
  else if (c.stage === "schedule") body = <ScheduleStep campaign={c} onChange={setData} />;
  else body = <RemindersStep campaign={c} onChange={setData} />;

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 space-y-3 border-b border-ink-200 bg-white px-6 py-3">
        <div className="flex flex-wrap items-center gap-4">
          <Link to="/editions" className="text-ink-500 hover:text-ink-900" aria-label="Back to editions"><ArrowLeft size={18} /></Link>
          <div className="min-w-0 flex-1">
            <h1 className="truncate font-display text-lg">Social campaign: {c.edition_title}</h1>
            <p className="text-xs text-ink-500">{c.brand_name}, {c.issue_label}</p>
          </div>
          {c.stage !== "new" && !c.busy && (
            <button
              className="btn-secondary"
              disabled={busy !== null}
              onClick={() => {
                if (window.confirm("Start over? All ideas, posts and the schedule of this edition are replaced.")) {
                  run("restart", () => api.analyze(c.edition_id, { count: c.requested_count, channels: c.channels, restart: true }));
                }
              }}
            >
              <RotateCcw size={14} /> Start over
            </button>
          )}
          <Link to={`/editions/${c.edition_id}`} className="btn-secondary"><FileText size={14} /> Print & newsletter</Link>
        </div>
        <Stepper stage={c.stage} />
      </header>
      {c.error && !c.busy && (
        <p role="alert" className="mx-6 mt-4 flex items-start gap-2 rounded-md border border-alert-100 bg-alert-100/60 px-4 py-3 text-sm text-alert-700">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {c.error}
        </p>
      )}
      <div className="p-6">{body}</div>
    </div>
  );
}
