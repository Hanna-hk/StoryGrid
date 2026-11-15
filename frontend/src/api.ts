import axios from "axios";
import type {
  AiStatus, Campaign, ScheduledPost, SocialChannel, SocialPost,
  Brand, BrandInput, Channel, Dashboard, EditionDetail, EditionSummary, MediaAsset, Project, Role, Template, WorkflowAction,
} from "./types";

const http = axios.create({ baseURL: "/api", timeout: 60000 });
let activeRole: Role = (localStorage.getItem("hub-role") as Role) || "editor";

export function setApiRole(role: Role) {
  activeRole = role;
  localStorage.setItem("hub-role", role);
}
http.interceptors.request.use((config) => {
  config.headers["X-Role"] = activeRole;
  return config;
});

export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d) => d.msg ?? String(d)).join("; ");
    if (err.code === "ERR_NETWORK" || !err.response) return "Cannot reach the StoryGrid API. Check that the backend is running on port 8000.";
    return err.message;
  }
  return err instanceof Error ? err.message : "Something went wrong.";
}

type DiscordResult = { sent: number; failed: { post_id: number; channel: string; error: string }[]; notes: string[] };
const data = <T>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const api = {
  dashboard: () => data<Dashboard>(http.get("/dashboard")),
  templates: () => data<Template[]>(http.get("/templates")),
  projects: () => data<Project[]>(http.get("/projects")),
  createProject: (body: { brand_id: number; name: string; description: string }) => data<Project>(http.post("/projects", body)),
  brands: () => data<Brand[]>(http.get("/brands")),
  createBrand: (body: BrandInput) => data<Brand>(http.post("/brands", body)),
  updateBrand: (id: number, body: BrandInput) => data<Brand>(http.put(`/brands/${id}`, body)),
  uploadLogo: (id: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return data<Brand>(http.post(`/brands/${id}/logo`, form));
  },
  editions: (params?: { project_id?: number; status?: string }) => data<EditionSummary[]>(http.get("/editions", { params })),
  edition: (id: number) => data<EditionDetail>(http.get(`/editions/${id}`)),
  upload: (form: FormData) => data<EditionDetail>(http.post("/upload", form, { timeout: 15 * 60 * 1000 })),
  setTemplate: (id: number, template_id: string) => data<EditionDetail>(http.patch(`/editions/${id}`, { template_id })),
  updateBlock: (id: number, blockId: number, content: string) => data<EditionDetail>(http.put(`/editions/${id}/blocks/${blockId}`, { content })),
  generate: (id: number, channels: Channel[]) => data<EditionDetail>(http.post(`/editions/${id}/generate`, { channels })),
  workflow: (id: number, action: WorkflowAction, reviewer: string, comment: string) =>
    data<EditionDetail>(http.post(`/editions/${id}/workflow`, { action, reviewer, comment })),
  remove: (id: number) => http.delete(`/editions/${id}`),
  assets: (kind?: string) => data<MediaAsset[]>(http.get("/assets", { params: { kind } })),

  // Social campaign
  aiStatus: () => data<AiStatus>(http.get("/ai/status")),
  campaignForEdition: (editionId: number) => data<Campaign>(http.get(`/editions/${editionId}/campaign`)),
  campaign: (id: number) => data<Campaign>(http.get(`/campaigns/${id}`)),
  analyze: (editionId: number, body: { count: number | null; channels: SocialChannel[]; restart?: boolean }) =>
    data<Campaign>(http.post(`/editions/${editionId}/campaign/analyze`, body)),
  regenerateIdeas: (id: number, feedback: string, count: number | null) =>
    data<Campaign>(http.post(`/campaigns/${id}/ideas/regenerate`, { feedback, count })),
  regenerateIdea: (ideaId: number, feedback: string) => data<Campaign>(http.post(`/ideas/${ideaId}/regenerate`, { feedback })),
  patchIdea: (ideaId: number, body: Partial<{ status: string; title: string; angle: string; image_path: string; image_mode: string }>) =>
    data<Campaign>(http.patch(`/ideas/${ideaId}`, body)),
  generateIdeaImage: (ideaId: number, prompt: string) => data<Campaign>(http.post(`/ideas/${ideaId}/generate-image`, { prompt })),
  aiVideo: (postId: number, prompt: string) => data<Campaign>(http.post(`/posts/${postId}/ai-video`, { prompt })),
  animatedVideo: (postId: number) => data<Campaign>(http.post(`/posts/${postId}/animated-video`)),
  approveIdeas: (id: number) => data<Campaign>(http.post(`/campaigns/${id}/ideas/approve`)),
  regeneratePost: (postId: number, feedback: string) => data<Campaign>(http.post(`/posts/${postId}/regenerate`, { feedback })),
  regenerateIdeaPosts: (ideaId: number, feedback: string) => data<Campaign>(http.post(`/ideas/${ideaId}/posts/regenerate`, { feedback })),
  patchPost: (postId: number, body: Partial<{ headline: string; subline: string; caption: string; hashtags: string[]; slides: string[]; status: string; feedback: string; scheduled_at: string }>) =>
    data<Campaign>(http.patch(`/posts/${postId}`, body)),
  discordStatus: () => data<{ connected: boolean }>(http.get("/discord/status")),
  sendPostToDiscord: (postId: number) => data<DiscordResult>(http.post(`/posts/${postId}/discord`, undefined, { timeout: 120000 })),
  sendCampaignToDiscord: (id: number) => data<DiscordResult>(http.post(`/campaigns/${id}/discord`, {}, { timeout: 10 * 60 * 1000 })),
  approvePosts: (id: number) => data<Campaign>(http.post(`/campaigns/${id}/posts/approve`)),
  reschedule: (id: number, body: { start_date: string | null; posts_per_week: number; timezone: string }) =>
    data<Campaign>(http.post(`/campaigns/${id}/schedule`, body)),
  approveSchedule: (id: number) => data<Campaign>(http.post(`/campaigns/${id}/schedule/approve`)),
  back: (id: number, stage: string) => data<Campaign>(http.post(`/campaigns/${id}/back`, { stage })),
  markPosted: (postId: number, posted: boolean) => data<SocialPost>(http.post(`/posts/${postId}/posted`, { posted })),
  schedule: () => data<ScheduledPost[]>(http.get("/schedule")),
  reminders: (withinMinutes: number) => data<ScheduledPost[]>(http.get("/reminders", { params: { within_minutes: withinMinutes } })),
  calendarUrl: (campaignId?: number) =>
    `/api/${campaignId ? `campaigns/${campaignId}/` : ""}calendar.ics?base_url=${encodeURIComponent(window.location.origin)}`,
  exportUrl: (campaignId: number) => `/api/campaigns/${campaignId}/export.zip`,
};
