import { ArrowLeft, BellRing, CalendarCheck, CalendarDays, Download, Loader2, PackageOpen, RefreshCw, Undo2, Zap } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api";
import { useApp } from "../../context";
import type { Campaign, PostIdea, SocialPost } from "../../types";
import { PostMedia } from "./PostsStep";
import DiscordButton from "./DiscordButton";
import { CopyText, PlatformBadge, StepHeader, useCampaignAction } from "./shared";

const ZONES = ["Europe/Berlin", "Europe/London", "Europe/Paris", "America/New_York", "America/Los_Angeles", "Asia/Tokyo", "UTC"];

const dayLabel = (iso: string) =>
  new Date(iso + "T00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });

function grouped(campaign: Campaign) {
  const rows: { post: SocialPost; idea: PostIdea }[] = [];
  for (const idea of campaign.ideas) for (const post of idea.posts) if (post.scheduled_at) rows.push({ post, idea });
  rows.sort((a, b) => (a.post.scheduled_at! < b.post.scheduled_at! ? -1 : 1));
  const days = new Map<string, typeof rows>();
  for (const row of rows) {
    const day = row.post.scheduled_at!.slice(0, 10);
    days.set(day, [...(days.get(day) ?? []), row]);
  }
  return days;
}

function WhenInput({ post, onChange, disabled }: { post: SocialPost; onChange: (c: Campaign) => void; disabled: boolean }) {
  const { busy, run } = useCampaignAction(onChange);
  const [value, setValue] = useState(post.scheduled_at ?? "");
  return (
    <span className="flex items-center gap-1">
      <input
        type="datetime-local"
        className="input w-52"
        value={value}
        disabled={disabled || busy !== null}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => value && value !== post.scheduled_at && run("t", () => api.patchPost(post.id, { scheduled_at: value }), "Moved.")}
        aria-label={`Date and time for the ${post.channel} post`}
      />
      {busy && <Loader2 size={14} className="animate-spin text-ink-500" />}
    </span>
  );
}

function Timeline({ campaign, onChange, editable, showActions }: { campaign: Campaign; onChange: (c: Campaign) => void; editable: boolean; showActions: boolean }) {
  const { notify } = useApp();
  const days = grouped(campaign);
  const [posted, setPosted] = useState<Record<number, boolean>>({});
  const now = Date.now();
  return (
    <ol className="space-y-5">
      {[...days.entries()].map(([day, rows]) => (
        <li key={day}>
          <h3 className="mb-2 flex items-center gap-2 text-sm font-medium text-ink-700"><CalendarDays size={15} /> {dayLabel(day)}</h3>
          <ul className="panel divide-y divide-ink-100">
            {rows.map(({ post, idea }) => {
              const isPosted = posted[post.id] ?? Boolean(post.posted_at);
              const due = new Date(post.scheduled_at!).getTime() <= now && !isPosted;
              return (
                <li key={post.id} className={`flex flex-wrap items-center gap-4 p-3 ${due && showActions ? "bg-amber-50" : ""}`}>
                  <PostMedia post={post} compact />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <PlatformBadge channel={post.channel} />
                      {!editable && <span className="text-sm font-medium">{post.scheduled_at!.slice(11, 16)}</span>}
                      {due && showActions && <span className="rounded bg-amber-200 px-1.5 text-xs font-medium text-amber-900">due now</span>}
                      {isPosted && <span className="rounded bg-emerald-100 px-1.5 text-xs font-medium text-emerald-800">posted</span>}
                    </div>
                    <p className="truncate text-sm font-medium">{idea.title}</p>
                    <p className="line-clamp-2 text-xs text-ink-500">{post.caption}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {editable && <WhenInput key={post.scheduled_at} post={post} onChange={onChange} disabled={campaign.busy} />}
                    {showActions && (
                      <>
                        <CopyText text={post.full_text} label="Copy" />
                        <DiscordButton postId={post.id} />
                        <a className="btn-secondary" href={post.video_url ?? post.image_url ?? "#"} download><Download size={14} /> Media</a>
                        <button
                          className={isPosted ? "btn-secondary" : "btn-primary"}
                          onClick={async () => {
                            try {
                              await api.markPosted(post.id, !isPosted);
                              setPosted((p) => ({ ...p, [post.id]: !isPosted }));
                            } catch (err) {
                              notify("error", errorMessage(err));
                            }
                          }}
                        >
                          {isPosted ? <Undo2 size={14} /> : <CalendarCheck size={14} />} {isPosted ? "Undo" : "Mark as posted"}
                        </button>
                      </>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </li>
      ))}
    </ol>
  );
}

export function ScheduleStep({ campaign, onChange }: { campaign: Campaign; onChange: (c: Campaign) => void }) {
  const { busy, run } = useCampaignAction(onChange);
  const [start, setStart] = useState(campaign.start_date ?? "");
  const [perWeek, setPerWeek] = useState(campaign.posts_per_week);
  const [zone, setZone] = useState(campaign.timezone);
  return (
    <div className="space-y-5">
      <StepHeader
        title="Proposed posting schedule"
        actions={
          <>
            <button className="btn-secondary" disabled={busy !== null} onClick={() => run("back", () => api.back(campaign.id, "posts"))}><ArrowLeft size={16} /> Back to posts</button>
            <button className="btn-primary" disabled={busy !== null} onClick={() => run("ok", () => api.approveSchedule(campaign.id), "Schedule saved. Reminders are on.")}>
              {busy === "ok" ? <Loader2 size={16} className="animate-spin" /> : <CalendarCheck size={16} />} Approve schedule
            </button>
          </>
        }
      >
        One story per posting day, so posts don't compete with each other. Each platform goes out at its usual peak time:
        LinkedIn 08:30, X 09:30, Instagram 11:00, TikTok 18:30, mid-week first (based on published “best time to post” studies).
        Change any date or time below.
      </StepHeader>
      <div className="panel flex flex-wrap items-end gap-3 p-4">
        <div><label className="label" htmlFor="sch-start">First posting day</label><input id="sch-start" type="date" className="input" value={start} onChange={(e) => setStart(e.target.value)} /></div>
        <div>
          <label className="label" htmlFor="sch-week">Stories per week</label>
          <select id="sch-week" className="input w-40" value={perWeek} onChange={(e) => setPerWeek(Number(e.target.value))}>
            {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n} per week</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="sch-tz">Time zone</label>
          <select id="sch-tz" className="input w-52" value={zone} onChange={(e) => setZone(e.target.value)}>
            {[...new Set([campaign.timezone, ...ZONES])].map((z) => <option key={z}>{z}</option>)}
          </select>
        </div>
        <button className="btn-secondary" disabled={busy !== null} onClick={() => run("re", () => api.reschedule(campaign.id, { start_date: start || null, posts_per_week: perWeek, timezone: zone }), "Schedule rebuilt.")}>
          <RefreshCw size={14} /> Rebuild schedule
        </button>
      </div>
      <Timeline campaign={campaign} onChange={onChange} editable showActions={false} />
    </div>
  );
}

export function RemindersStep({ campaign, onChange }: { campaign: Campaign; onChange: (c: Campaign) => void }) {
  const { busy, run } = useCampaignAction(onChange);
  const [permission, setPermission] = useState(typeof Notification !== "undefined" ? Notification.permission : "denied");
  return (
    <div className="space-y-5">
      <StepHeader
        title="Saved. We'll remind you when it's time to post."
        actions={
          <>
            <button className="btn-secondary" disabled={busy !== null} onClick={() => run("back", () => api.back(campaign.id, "schedule"))}><ArrowLeft size={16} /> Change schedule</button>
            <DiscordButton campaignId={campaign.id} label="Send all to Discord" />
            <a className="btn-secondary" href={api.calendarUrl(campaign.id)}><CalendarDays size={16} /> Add to calendar (.ics)</a>
            <a className="btn-primary" href={api.exportUrl(campaign.id)}><PackageOpen size={16} /> Download posting kit (.zip)</a>
          </>
        }
      >
        Platforms don't let this tool post for you without a connected account, so you get reminders instead: in this app (while it's open),
        as browser notifications, and in your own calendar app (60 and 10 minutes before each post). The ZIP holds every image, video and
        caption plus a schedule.csv for bulk-upload tools.
      </StepHeader>
      <div className="grid gap-4 md:grid-cols-2">
        <div className="panel flex items-start gap-3 p-4 text-sm">
          <BellRing size={20} className="mt-0.5 shrink-0 text-accent-600" />
          <div>
            <p className="font-medium">Browser notifications: {permission === "granted" ? "on" : permission === "denied" ? "blocked" : "off"}</p>
            <p className="text-ink-500">Shown when a post is due and StoryGrid is open in a tab.</p>
            {permission === "default" && (
              <button className="btn-secondary mt-2" onClick={async () => setPermission(await Notification.requestPermission())}>Turn on notifications</button>
            )}
          </div>
        </div>
        <div className="panel flex items-start gap-3 p-4 text-sm">
          <Zap size={20} className="mt-0.5 shrink-0 text-accent-600" />
          <div>
            <p className="font-medium">Want it fully automatic?</p>
            <p className="text-ink-500">
              Connect a scheduler such as Buffer (Essentials plan, roughly $5–6 per channel per month) and import schedule.csv or the posts,
              and they publish themselves at these times. See the README for how the integration would work.
            </p>
          </div>
        </div>
      </div>
      <Timeline campaign={campaign} onChange={onChange} editable={false} showActions />
    </div>
  );
}
