import { ArrowLeft, ArrowRight, Check, Clapperboard, Download, Film, ImageIcon, Loader2, MessageSquareWarning, RefreshCw, Save } from "lucide-react";
import { ImagePicker, ImageSourceBadge } from "./IdeasStep";
import { useEffect, useState } from "react";
import { api } from "../../api";
import type { Campaign, PostIdea, SocialChannel, SocialPost } from "../../types";
import DiscordButton from "./DiscordButton";
import { CopyText, PLATFORM, PlatformBadge, StepHeader, useCampaignAction } from "./shared";

export function PostMedia({ post, compact = false }: { post: SocialPost; compact?: boolean }) {
  const max = compact ? "max-h-40" : "max-h-[460px]";
  if (post.video_url) {
    return <video key={post.video_url} src={post.video_url} poster={post.image_url ?? undefined} controls muted loop playsInline className={`${max} w-auto rounded-lg shadow`} />;
  }
  return post.image_url ? <img src={post.image_url} alt={`${post.channel} post`} className={`${max} w-auto rounded-lg shadow`} /> : null;
}

function PostEditor({ campaign, idea, post, onChange, disabled }: { campaign: Campaign; idea: PostIdea; post: SocialPost; onChange: (c: Campaign) => void; disabled: boolean }) {
  const [picking, setPicking] = useState(false);
  const [videoPrompt, setVideoPrompt] = useState("");
  const sora = campaign.media.video === "OpenAI Sora";
  const { busy, run } = useCampaignAction(onChange);
  const [headline, setHeadline] = useState(post.headline);
  const [subline, setSubline] = useState(post.subline);
  const [caption, setCaption] = useState(post.caption);
  const [tags, setTags] = useState(post.hashtags.join(" "));
  const [slides, setSlides] = useState(post.slides.join("\n"));
  const [feedback, setFeedback] = useState(post.feedback);
  useEffect(() => {
    setHeadline(post.headline); setSubline(post.subline); setCaption(post.caption);
    setTags(post.hashtags.join(" ")); setSlides(post.slides.join("\n")); setFeedback(post.feedback);
  }, [post.id, post.version, post.updated_at]);

  const tagList = tags.split(/[\s,]+/).filter(Boolean);
  const length = (caption + (tagList.length ? "\n\n" + tagList.join(" ") : "")).length;
  const over = length > post.limit;
  const dirty = headline !== post.headline || subline !== post.subline || caption !== post.caption || tags !== post.hashtags.join(" ") || slides !== post.slides.join("\n");
  const off = disabled || busy !== null;

  const save = () =>
    run("save", () => api.patchPost(post.id, { headline, subline, caption, hashtags: tagList, ...(post.channel === "tiktok" ? { slides: slides.split("\n") } : {}) }), "Saved. The picture was redrawn if the headline changed.");

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
      <div className="flex flex-col items-center gap-2 rounded-lg bg-ink-100 p-4">
        <PostMedia post={post} />
        <p className="flex flex-wrap items-center justify-center gap-2 text-xs text-ink-500">
          {post.width}×{post.height}px · {post.format} · v{post.version} <ImageSourceBadge idea={idea} />
          {post.channel === "tiktok" && <span className="rounded bg-ink-200 px-1.5 py-0.5 text-[11px]">{post.video_source === "sora" ? "AI video clip" : "Animated photo video"}</span>}
        </p>
        <div className="flex flex-wrap justify-center gap-2">
          <button className="btn-secondary" disabled={disabled || busy !== null} onClick={() => setPicking(true)}><ImageIcon size={14} /> Change / generate picture</button>
          {post.image_url && <a className="btn-secondary" href={post.image_url} download><Download size={14} /> Image</a>}
          {post.video_url && <a className="btn-secondary" href={post.video_url} download><Download size={14} /> Video</a>}
        </div>
        {post.channel === "tiktok" && (
          <div className="w-full space-y-2 rounded-md bg-white p-3 text-xs">
            {sora ? (
              <>
                <p className="font-medium text-ink-700">AI video clip (OpenAI Sora, paid per second)</p>
                <input className="input" value={videoPrompt} onChange={(e) => setVideoPrompt(e.target.value)} placeholder={`Optional: describe the clip. Default: ${idea.image_prompt.slice(0, 60)}…`} aria-label="Video prompt" />
                <div className="flex flex-wrap gap-2">
                  <button className="btn-primary" disabled={disabled || busy !== null} onClick={() => run("sora", () => api.aiVideo(post.id, videoPrompt))}><Clapperboard size={14} /> Generate AI video clip</button>
                  {post.video_source === "sora" && <button className="btn-secondary" disabled={disabled || busy !== null} onClick={() => run("anim", () => api.animatedVideo(post.id))}><Film size={14} /> Use photo video instead</button>}
                </div>
              </>
            ) : (
              <p className="text-ink-500">The video is animated from the article's photos and AI-generated pictures. For fully AI-generated video clips set <code>CONTENT_HUB_VIDEO_PROVIDER=sora</code> with an OpenAI key (see README).</p>
            )}
          </div>
        )}
        {picking && <ImagePicker campaign={campaign} idea={idea} onChange={onChange} onClose={() => setPicking(false)} />}
      </div>
      <div className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <div><label className="label" htmlFor={`h-${post.id}`}>Text on the picture</label><input id={`h-${post.id}`} className="input" value={headline} onChange={(e) => setHeadline(e.target.value)} maxLength={90} /></div>
          <div><label className="label" htmlFor={`s-${post.id}`}>Small line under it</label><input id={`s-${post.id}`} className="input" value={subline} onChange={(e) => setSubline(e.target.value)} maxLength={140} /></div>
        </div>
        {post.channel === "tiktok" && (
          <div><label className="label" htmlFor={`sl-${post.id}`}>Video text, one line per scene</label><textarea id={`sl-${post.id}`} className="input h-24" value={slides} onChange={(e) => setSlides(e.target.value)} /></div>
        )}
        <div>
          <div className="flex items-center justify-between">
            <label className="label" htmlFor={`c-${post.id}`}>Caption</label>
            <span className={`text-xs ${over ? "font-medium text-alert-700" : "text-ink-500"}`}>{length} / {post.limit} characters</span>
          </div>
          <textarea id={`c-${post.id}`} className="input h-40" value={caption} onChange={(e) => setCaption(e.target.value)} />
        </div>
        <div><label className="label" htmlFor={`t-${post.id}`}>Hashtags</label><input id={`t-${post.id}`} className="input" value={tags} onChange={(e) => setTags(e.target.value)} /></div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-secondary" disabled={off || !dirty || over} onClick={save}>{busy === "save" ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />} Save edits</button>
          <button className={post.status === "approved" ? "btn-primary !bg-emerald-600" : "btn-primary"} disabled={off || dirty} onClick={() => run("ok", () => api.patchPost(post.id, { status: post.status === "approved" ? "draft" : "approved" }))}>
            <Check size={14} /> {post.status === "approved" ? "Approved" : "Approve"}
          </button>
          <CopyText text={post.full_text} label="Copy caption" />
          <DiscordButton postId={post.id} />
        </div>
        <div className={`space-y-2 rounded-md p-3 ${post.status === "changes_requested" ? "bg-alert-100/60" : "bg-ink-50"}`}>
          <label className="label" htmlFor={`f-${post.id}`}>Feedback for the AI</label>
          <input id={`f-${post.id}`} className="input" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="e.g. 'less formal', 'mention the 14.1 million', 'shorter hook'" />
          <div className="flex flex-wrap gap-2">
            <button className="btn-secondary" disabled={off} onClick={() => run("rg", () => api.regeneratePost(post.id, feedback))}>
              {busy === "rg" ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Regenerate this post
            </button>
            <button className="btn-danger" disabled={off} onClick={() => run("flag", () => api.patchPost(post.id, { status: "changes_requested", feedback }))}>
              <MessageSquareWarning size={14} /> Mark: needs changes
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function IdeaPosts({ campaign, idea, onChange, disabled }: { campaign: Campaign; idea: PostIdea; onChange: (c: Campaign) => void; disabled: boolean }) {
  const [tab, setTab] = useState<SocialChannel>(idea.posts[0]?.channel ?? "instagram");
  const { busy, run } = useCampaignAction(onChange);
  const [feedback, setFeedback] = useState("");
  const post = idea.posts.find((p) => p.channel === tab) ?? idea.posts[0];
  const approved = idea.posts.filter((p) => p.status === "approved").length;
  return (
    <section className="panel overflow-hidden">
      <header className="flex flex-wrap items-center gap-3 border-b border-ink-200 px-5 py-3">
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-display text-lg">{idea.position + 1}. {idea.title}</h3>
          <p className="text-xs text-ink-500">{approved} of {idea.posts.length} approved</p>
        </div>
        <input className="input w-64" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Feedback for all platforms" aria-label="Feedback for all posts of this idea" />
        <button className="btn-secondary" disabled={disabled || busy !== null} onClick={() => run("all", () => api.regenerateIdeaPosts(idea.id, feedback))}>
          <RefreshCw size={14} /> Regenerate all {idea.posts.length}
        </button>
      </header>
      <div role="tablist" className="flex gap-1 border-b border-ink-200 px-4">
        {idea.posts.map((p) => {
          const { label, icon: Icon } = PLATFORM[p.channel];
          return (
            <button key={p.channel} role="tab" aria-selected={tab === p.channel} onClick={() => setTab(p.channel)} className={`relative flex items-center gap-1.5 px-3 py-2.5 text-sm ${tab === p.channel ? "font-medium text-ink-900 after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:bg-accent-500" : "text-ink-500 hover:text-ink-800"}`}>
              <Icon size={14} /> {label}
              {p.status === "approved" && <Check size={13} className="text-emerald-600" aria-label="approved" />}
              {p.status === "changes_requested" && <span className="h-2 w-2 rounded-full bg-alert-600" aria-label="needs changes" />}
            </button>
          );
        })}
      </div>
      <div className="p-5">{post && <PostEditor campaign={campaign} idea={idea} post={post} onChange={onChange} disabled={disabled} />}</div>
    </section>
  );
}

export default function PostsStep({ campaign, onChange }: { campaign: Campaign; onChange: (c: Campaign) => void }) {
  const { busy, run } = useCampaignAction(onChange);
  const ideas = campaign.ideas.filter((i) => i.status === "approved");
  const posts = ideas.flatMap((i) => i.posts);
  const flagged = posts.filter((p) => p.status === "changes_requested").length;
  const approved = posts.filter((p) => p.status === "approved").length;
  return (
    <div className="space-y-5">
      <StepHeader
        title={`${posts.length} posts ready for review`}
        actions={
          <>
            <button className="btn-secondary" disabled={busy !== null} onClick={() => run("back", () => api.back(campaign.id, "ideas"))}><ArrowLeft size={16} /> Back to ideas</button>
            <DiscordButton campaignId={campaign.id} label={`Send all ${posts.length} to Discord`} />
            <button className="btn-primary" disabled={busy !== null || flagged > 0} title={flagged ? "Some posts are marked 'needs changes'" : undefined} onClick={() => run("approve", () => api.approvePosts(campaign.id), "Posts approved. Here is the proposed schedule.")}>
              {busy === "approve" ? <Loader2 size={16} className="animate-spin" /> : <ArrowRight size={16} />} Approve all & plan schedule
            </button>
          </>
        }
      >
        {approved} approved, {flagged} need changes. Every picture carries <strong>{campaign.trademark}</strong>. “Approve all” approves every post not marked as needing changes.
        <div className="mt-2 flex flex-wrap gap-1">{campaign.channels.map((c) => <PlatformBadge key={c} channel={c} />)}</div>
      </StepHeader>
      {campaign.notice && <p className="whitespace-pre-line rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">{campaign.notice}</p>}
      {ideas.map((idea) => <IdeaPosts key={idea.id} campaign={campaign} idea={idea} onChange={onChange} disabled={busy !== null} />)}
    </div>
  );
}
