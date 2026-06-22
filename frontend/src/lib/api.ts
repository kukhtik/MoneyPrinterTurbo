// ─── Storybeam API Client ────────────────────────────────────────────────────
// Base: /api/v1  (proxied by Vite → http://127.0.0.1:8080)
// Auth: X-Api-Key header, value stored in localStorage under 'storybeam_api_key'
// ─────────────────────────────────────────────────────────────────────────────

const BASE = "/api/v1";
const API_KEY_STORAGE = "storybeam_api_key";

// ── Auth key helpers ──────────────────────────────────────────────────────────
export const getApiKey = (): string | null =>
  localStorage.getItem(API_KEY_STORAGE);

export const setApiKey = (key: string): void =>
  localStorage.setItem(API_KEY_STORAGE, key);

export const clearApiKey = (): void =>
  localStorage.removeItem(API_KEY_STORAGE);

// ── 401 signal ────────────────────────────────────────────────────────────────
type UnauthorizedListener = () => void;
const unauthorizedListeners: UnauthorizedListener[] = [];

export function onUnauthorized(fn: UnauthorizedListener): () => void {
  unauthorizedListeners.push(fn);
  return () => {
    const idx = unauthorizedListeners.indexOf(fn);
    if (idx !== -1) unauthorizedListeners.splice(idx, 1);
  };
}

function signalUnauthorized(): void {
  unauthorizedListeners.forEach((fn) => fn());
}

// ── Typed API error ───────────────────────────────────────────────────────────
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly body: unknown,
    message?: string,
  ) {
    super(message ?? `API error ${status}`);
    this.name = "ApiError";
  }
}

// ── Core fetch wrapper ────────────────────────────────────────────────────────
async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const key = getApiKey();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (key) headers["X-Api-Key"] = key;

  const res = await fetch(`${BASE}${path}`, { ...init, headers });

  if (res.status === 401) {
    signalUnauthorized();
    throw new ApiError(401, null, "Unauthorized — check your API key");
  }

  if (!res.ok) {
    let body: unknown;
    try {
      body = await res.json();
    } catch {
      body = await res.text();
    }
    throw new ApiError(res.status, body);
  }

  // 204 No Content
  if (res.status === 204) return undefined as T;

  return res.json() as Promise<T>;
}

// ─── Shared types ─────────────────────────────────────────────────────────────

export interface PaginatedList<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export type TaskStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";

export interface Task {
  id: string;
  status: TaskStatus;
  progress: number;
  created_at: string;
  updated_at: string;
  params: Record<string, unknown>;
  result?: TaskResult;
  error?: string;
  logs?: string[];
}

export interface TaskResult {
  video_url?: string;
  thumbnail_url?: string;
  duration?: number;
}

export interface TaskCreateParams {
  video_subject?: string;
  video_script?: string;
  video_language?: string;
  voice_name?: string;
  video_terms?: string[];
  [key: string]: unknown;
}

export interface Voice {
  name: string;
  language: string;
  gender: "male" | "female" | "neutral";
  engine: string;
  preview_url?: string;
}

export interface VoicePreviewRequest {
  voice_name: string;
  text: string;
}

export interface LlmProvider {
  id: string;
  name: string;
  models: string[];
}

export interface AppConfig {
  llm_provider: string;
  llm_model: string;
  voice_engine: string;
  default_language: string;
  [key: string]: unknown;
}

export interface UploadResponse {
  url: string;
  filename: string;
  size: number;
}

export interface Prompt {
  id: string;
  name: string;
  content: string;
  category?: string;
}

export interface AdvisorRequest {
  subject: string;
  language?: string;
}

export interface AdvisorResponse {
  suggestions: string[];
  topics: string[];
}

export interface AdvisorChatRequest {
  subject: string;
  language?: string;
  question: string;
  history?: Array<{ role: "user" | "assistant"; content: string }>;
}

export interface AdvisorChatResponse {
  answer: string;
}

export interface OllamaModel {
  name: string;
  size: number;
  modified_at: string;
}

export interface Topic {
  id: string;
  title: string;
  description?: string;
  category?: string;
}

export interface YouTubeStatus {
  authenticated: boolean;
  channel_name?: string;
  channel_id?: string;
}

export interface YouTubeUploadRequest {
  task_id: string;
  title: string;
  description?: string;
  tags?: string[];
  privacy?: "public" | "private" | "unlisted";
}

export interface YouTubeUploadResponse {
  video_id: string;
  video_url: string;
}

export interface BatchCreateRequest {
  subjects: string[];
  common_params?: Partial<TaskCreateParams>;
}

export interface BatchJob {
  id: string;
  status: TaskStatus;
  total: number;
  completed: number;
  failed: number;
  task_ids: string[];
  created_at: string;
}

export interface MusicTrack {
  id: string;
  name: string;
  url: string;
  duration?: number;
  genre?: string;
}

export interface VideoMaterial {
  id: string;
  url: string;
  thumbnail_url?: string;
  duration?: number;
  source: string;
  keywords?: string[];
}

export interface TranslateRequest {
  target_language: string;
}

export interface TranslateResponse {
  translated_script: string;
  target_language: string;
}

export interface ScriptGenerateRequest {
  subject: string;
  language?: string;
  paragraphs?: number;
}

export interface ScriptGenerateResponse {
  script: string;
}

export interface TermsRequest {
  script: string;
  amount?: number;
}

export interface TermsResponse {
  terms: string[];
}

export interface SocialMetadataRequest {
  script: string;
  platform?: string;
}

export interface SocialMetadataResponse {
  title: string;
  description: string;
  hashtags: string[];
}

export interface FontInfo {
  name: string;
  filename: string;
  preview_url?: string;
}

// ─── API methods ──────────────────────────────────────────────────────────────

// Tasks
export const tasksApi = {
  list: (page = 1, size = 20): Promise<PaginatedList<Task>> =>
    request(`/tasks?page=${page}&size=${size}`),

  get: (id: string): Promise<Task> =>
    request(`/tasks/${id}`),

  create: (params: TaskCreateParams | TaskVideoRequest): Promise<Task> =>
    request("/tasks", { method: "POST", body: JSON.stringify(params) }),

  delete: (id: string): Promise<void> =>
    request(`/tasks/${id}`, { method: "DELETE" }),
};

// Scripts
export const scriptsApi = {
  generate: (body: ScriptGenerateRequest): Promise<ScriptGenerateResponse> =>
    request("/scripts", { method: "POST", body: JSON.stringify(body) }),
};

// Terms
export const termsApi = {
  extract: (body: TermsRequest): Promise<TermsResponse> =>
    request("/terms", { method: "POST", body: JSON.stringify(body) }),
};

// Social metadata
export const socialMetadataApi = {
  generate: (body: SocialMetadataRequest): Promise<SocialMetadataResponse> =>
    request("/social-metadata", { method: "POST", body: JSON.stringify(body) }),
};

// Voices
export const voicesApi = {
  list: (): Promise<Voice[]> =>
    request("/voices"),

  preview: (body: VoicePreviewRequest): Promise<Blob> =>
    fetch(`${BASE}/voices/preview`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(getApiKey() ? { "X-Api-Key": getApiKey()! } : {}),
      },
      body: JSON.stringify(body),
    }).then((r) => {
      if (!r.ok) throw new ApiError(r.status, null);
      return r.blob();
    }),
};

// Fonts
export const fontsApi = {
  list: (): Promise<FontInfo[]> =>
    request("/fonts"),
};

// LLM Providers
export const llmApi = {
  providers: (): Promise<LlmProvider[]> =>
    request("/llm/providers"),
};

// Config
export const configApi = {
  get: (): Promise<AppConfig> =>
    request("/config"),

  put: (config: Partial<AppConfig>): Promise<AppConfig> =>
    request("/config", { method: "PUT", body: JSON.stringify(config) }),
};

// Uploads
export const uploadsApi = {
  upload: (file: File, category?: string): Promise<UploadResponse> => {
    const fd = new FormData();
    fd.append("file", file);
    if (category) fd.append("category", category);
    const key = getApiKey();
    return fetch(`${BASE}/uploads`, {
      method: "POST",
      headers: key ? { "X-Api-Key": key } : {},
      body: fd,
    }).then(async (r) => {
      if (r.status === 401) { signalUnauthorized(); throw new ApiError(401, null); }
      if (!r.ok) throw new ApiError(r.status, await r.json());
      return r.json() as Promise<UploadResponse>;
    });
  },
};

// Prompts
export const promptsApi = {
  get: (id: string): Promise<Prompt> =>
    request(`/prompts/${id}`),

  put: (id: string, content: string): Promise<Prompt> =>
    request(`/prompts/${id}`, { method: "PUT", body: JSON.stringify({ content }) }),

  list: (): Promise<Prompt[]> =>
    request("/prompts"),
};

// Advisor
export const advisorApi = {
  advise: (body: AdvisorRequest): Promise<AdvisorResponse> =>
    request("/advisor", { method: "POST", body: JSON.stringify(body) }),
  chat: (body: AdvisorChatRequest): Promise<AdvisorChatResponse> =>
    request("/advisor/chat", { method: "POST", body: JSON.stringify(body) }),
};

// Ollama
export const ollamaApi = {
  models: (): Promise<OllamaModel[]> =>
    request("/ollama/models"),
};

// Topics
export const topicsApi = {
  list: (): Promise<Topic[]> =>
    request("/topics"),
};

// YouTube
export const youtubeApi = {
  status: (): Promise<YouTubeStatus> =>
    request("/youtube/status"),

  upload: (body: YouTubeUploadRequest): Promise<YouTubeUploadResponse> =>
    request("/youtube/upload", { method: "POST", body: JSON.stringify(body) }),
};

// Batch
export const batchApi = {
  create: (body: BatchCreateRequest): Promise<BatchJob> =>
    request("/batch", { method: "POST", body: JSON.stringify(body) }),

  get: (id: string): Promise<BatchJob> =>
    request(`/batch/${id}`),
};

// Music
export const musicsApi = {
  list: (): Promise<MusicTrack[]> =>
    request("/musics"),
};

// Video materials
export const videoMaterialsApi = {
  search: (keywords: string[]): Promise<VideoMaterial[]> =>
    request("/video_materials?" + keywords.map((k) => `keyword=${encodeURIComponent(k)}`).join("&")),
};

// Translate task
export const translateApi = {
  translate: (taskId: string, body: TranslateRequest): Promise<TranslateResponse> =>
    request(`/tasks/${taskId}/translate`, { method: "POST", body: JSON.stringify(body) }),
};

// ─── Genres ───────────────────────────────────────────────────────────────────

export interface TaskVideoRequest {
  video_subject: string;
  video_script?: string;
  video_language?: string;
  voice_name?: string;
  voice_volume?: number;
  voice_rate?: number;
  video_terms?: string[];
  video_aspect?: "9:16" | "16:9" | "1:1";
  video_clip_duration?: number;
  video_count?: number;
  video_source?: string;
  video_concat_mode?: "random" | "sequential";
  bgm_volume?: number;
  subtitle_enabled?: boolean;
  subtitle_font_name?: string;
  subtitle_font_size?: number;
  subtitle_color?: string;
  n_threads?: number;
  paragraph_number?: number;
  genre_id?: string;
}

export interface Genre {
  id: string;
  name: string;
  defaults?: Partial<TaskVideoRequest>;
}

export interface GenreCreateRequest {
  name: string;
  defaults?: Record<string, unknown>;
}

export interface TopicGenerateRequest {
  niche?: string;
  subject?: string;
  count?: number;
  language?: string;
}

export interface TopicGenerateResponse {
  topics: string[];
}

export interface TranslateJobStatus {
  job_id: string;
  status: TaskStatus;
  progress?: number;
  result?: TranslateResponse;
  error?: string;
}

export const genresApi = {
  list: (): Promise<Genre[]> => request("/genres"),
  create: (body: GenreCreateRequest): Promise<Genre> =>
    request("/genres", { method: "POST", body: JSON.stringify(body) }),
};

export const topicGenerateApi = {
  generate: (body: TopicGenerateRequest): Promise<TopicGenerateResponse> =>
    request("/topics", { method: "POST", body: JSON.stringify(body) }),
};

export const translateJobApi = {
  getStatus: (jobId: string): Promise<TranslateJobStatus> =>
    request(`/translate/${jobId}`),
};
