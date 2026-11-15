import { CalendarCheck, CalendarDays, Download, Undo2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import { PostMedia } from "../components/campaign/PostsStep";
import { CopyText, PlatformBadge } from "../components/campaign/shared";
import { Empty, ErrorNote, PageHeader, Spinner } from "../components/ui";
import { useApp } from "../context";
import { useLoad } from "../hooks";
import type { ScheduledPost } from "../types";

export default function PostingCalendar() {
  const { notify } = useApp();
  const { data, setData, loading, error, reload } = useLoad(api.schedule, []);
  const [showPosted, setShowPosted] = useState(false);
  const now = Date.now();
  const rows = (data ?? []).filter((p) => showPosted || !p.posted_at);
  const days = new Map<string, ScheduledPost[]>();
  for (const row of rows) days.set(row.scheduled_at!.slice(0, 10), [...(days.get(row.scheduled_at!.slice(0, 10)) ?? []), row]);

  async function toggle(post: ScheduledPost) {
    try {
      const updated = await api.markPosted(post.id, !post.posted_at);
      setData((data ?? []).map((p) => (p.id === post.id ? { ...p, posted_at: updated.posted_at } : p)));
    } catch (err) {
      notify("error", errorMessage(err));
    }
  }

  return (
    <>
      <PageHeader
        title="Posting calendar"
        subtitle="Every approved post across all editions. Reminders pop up here when one is due."
        actions={
          <>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={showPosted} onChange={(e) => setShowPosted(e.target.checked)} /> Show posted</label>
            <a className="btn-secondary" href={api.calendarUrl()}><Download size={16} /> Whole calendar (.ics)</a>
          </>
        }
      />
      <div className="mx-auto max-w-5xl space-y-6 p-8">
        {loading && !data ? <Spinner /> : error ? <ErrorNote message={error} onRetry={reload} /> : rows.length === 0 ? (
          <Empty title="Nothing scheduled" body="Approve a schedule in an edition's social campaign and the posts show up here." />
        ) : (
          [...days.entries()].map(([day, posts]) => (
            <section key={day}>
              <h2 className="mb-2 flex items-center gap-2 text-sm font-medium text-ink-700">
                <CalendarDays size={15} /> {new Date(day + "T00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}
              </h2>
              <ul className="panel divide-y divide-ink-100">
                {posts.map((post) => {
                  const due = !post.posted_at && new Date(post.scheduled_utc).getTime() <= now;
                  return (
                    <li key={post.id} className={`flex flex-wrap items-center gap-4 p-3 ${due ? "bg-amber-50" : ""}`}>
                      <PostMedia post={post} compact />
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <PlatformBadge channel={post.channel} />
                          <span className="text-sm font-medium">{post.scheduled_at!.slice(11, 16)}</span>
                          <span className="text-xs text-ink-500">{post.timezone}</span>
                          {due && <span className="rounded bg-amber-200 px-1.5 text-xs font-medium text-amber-900">due now</span>}
                          {post.posted_at && <span className="rounded bg-emerald-100 px-1.5 text-xs font-medium text-emerald-800">posted</span>}
                        </div>
                        <p className="truncate text-sm font-medium">{post.idea_title}</p>
                        <Link to={`/editions/${post.edition_id}/campaign`} className="text-xs text-accent-700 hover:underline">{post.edition_title}</Link>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <CopyText text={post.full_text} label="Copy" />
                        <a className="btn-secondary" href={post.video_url ?? post.image_url ?? "#"} download><Download size={14} /> Media</a>
                        <button className={post.posted_at ? "btn-secondary" : "btn-primary"} onClick={() => toggle(post)}>
                          {post.posted_at ? <Undo2 size={14} /> : <CalendarCheck size={14} />} {post.posted_at ? "Undo" : "Mark as posted"}
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        )}
      </div>
    </>
  );
}
