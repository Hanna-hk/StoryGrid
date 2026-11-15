export type Role = "editor" | "art_director" | "publisher";
export type Channel = "print" | "newsletter" | "instagram" | "linkedin" | "x";
export type Status = "draft" | "in_review" | "changes_requested" | "approved" | "distributed";
export type WorkflowAction = "submit" | "approve" | "request_changes" | "distribute";

export const CHANNELS: { id: Channel; label: string }[] = [
  { id: "print", label: "Print PDF" },
  { id: "newsletter", label: "Newsletter" },
  { id: "instagram", label: "Instagram" },
  { id: "linkedin", label: "LinkedIn" },
  { id: "x", label: "X" },
];

export interface Brand {
  id: number;
  name: string;
  primary_color: string;
  secondary_color: string;
  accent_color: string;
  heading_font: string;
  body_font: string;
  voice_notes: string;
  trademark: string;
  logo_url: string | null;
}
export type BrandInput = Omit<Brand, "id" | "logo_url">;

export interface Project {
  id: number;
  name: string;
  description: string;
  brand_id: number;
  brand_name: string;
}
export interface Template {
  id: string;
  name: string;
  description: string;
}
export interface Block {
  id: number;
  block_type: string;
  content: string;
  position: number;
  updated_at: string;
}
export interface Asset {
  id: number;
  kind: string;
  filename: string;
  url: string;
  web_url: string | null;
  color_space: string;
  width: number | null;
  height: number | null;
}
export interface MediaAsset extends Asset {
  edition_id: number;
  edition_title: string;
  issue_label: string;
  project_name: string;
}
export interface Output {
  id: number;
  channel: Channel;
  template_id: string;
  file_url: string | null;
  copy_text: string;
  html: string | null;
  meta: Record<string, any>;
  created_at: string;
}
export interface Approval {
  id: number;
  reviewer: string;
  role: string;
  decision: string;
  comment: string;
  created_at: string;
}
export interface EditionSummary {
  id: number;
  project_id: number;
  project_name: string;
  brand_name: string;
  title: string;
  issue_label: string;
  publish_date: string;
  status: Status;
  template_id: string;
  has_outputs: boolean;
}
export interface EditionDetail extends EditionSummary {
  content_updated_at: string;
  stale: boolean;
  brand: Brand;
  blocks: Block[];
  assets: Asset[];
  outputs: Output[];
  approvals: Approval[];
}
export interface Dashboard {
  total: number;
  counts: Record<string, number>;
  stale: number;
  recent: EditionSummary[];
}

export const STATUS_LABEL: Record<Status, string> = {
  draft: "Draft",
  in_review: "Pending review",
  changes_requested: "Changes requested",
  approved: "Approved",
  distributed: "Approved & scheduled",
};
export const ROLE_LABEL: Record<Role, string> = {
  editor: "Editor",
  art_director: "Art director",
  publisher: "Publisher",
};

// ---------------------------------------------------------------------------
// Social campaign
// ---------------------------------------------------------------------------
export type SocialChannel = "instagram" | "linkedin" | "x" | "tiktok";
export type CampaignStage = "new" | "ideas" | "posts" | "schedule" | "scheduled";

export const SOCIAL_CHANNELS: { id: SocialChannel; label: string }[] = [
  { id: "instagram", label: "Instagram" },
  { id: "linkedin", label: "LinkedIn" },
  { id: "x", label: "X" },
  { id: "tiktok", label: "TikTok" },
];

export interface AiStatus {
  enabled: boolean;
  provider: string | null;
  model: string | null;
  note: string;
  media?: MediaStatus;
  translation?: { order: string[]; last_used: string };
}
export interface MediaStatus {
  images: string;
  image_model: string | null;
  video: string;
}
export interface SourcePageInfo {
  page_no: number;
  label: string;
  origin: string;
  image_url: string | null;
  image_path: string | null;
  photo_url: string | null;
  photo_path: string | null;
  photos: { path: string; url: string }[];
  heading: string;
  text_source: "embedded" | "ocr" | "none";
  characters: number;
}
export interface SocialPost {
  id: number;
  idea_id: number;
  channel: SocialChannel;
  headline: string;
  subline: string;
  caption: string;
  hashtags: string[];
  slides: string[];
  full_text: string;
  characters: number;
  limit: number;
  image_url: string | null;
  video_url: string | null;
  video_source: "animated" | "sora";
  width: number;
  height: number;
  format: string;
  status: "draft" | "approved" | "changes_requested";
  feedback: string;
  version: number;
  scheduled_at: string | null;
  posted_at: string | null;
  updated_at: string | null;
}
export interface ScheduledPost extends SocialPost {
  campaign_id: number;
  edition_id: number;
  edition_title: string;
  idea_title: string;
  timezone: string;
  scheduled_utc: string;
}
export interface PostIdea {
  id: number;
  position: number;
  title: string;
  angle: string;
  why: string;
  facts: string[];
  pages: number[];
  image_url: string | null;
  image_path: string | null;
  image_mode: "photo" | "page" | "split";
  image_source: "article" | "generated" | "page";
  image_prompt: string;
  article_photos: { path: string; url: string; page: number }[];
  generated: { path: string; url: string }[];
  status: "proposed" | "approved" | "rejected";
  version: number;
  posts: SocialPost[];
}
export interface Campaign {
  id: number;
  edition_id: number;
  edition_title: string;
  issue_label: string;
  brand_name: string;
  trademark: string;
  stage: CampaignStage;
  busy: boolean;
  progress: number;
  progress_note: string;
  error: string;
  channels: SocialChannel[];
  requested_count: number | null;
  source_language: string;
  translated: boolean;
  ai_used: string;
  start_date: string | null;
  posts_per_week: number;
  timezone: string;
  ai: AiStatus;
  media: MediaStatus;
  translation: { order: string[]; last_used: string };
  notice: string;
  pages: SourcePageInfo[];
  ideas: PostIdea[];
}
