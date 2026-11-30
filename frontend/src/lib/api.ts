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

// ── Backend envelope unwrapper ────────────────────────────────────────────────

interface BackendEnvelope<T> {
  status: number;
  message: string;
  data: T;
}

// ─── Shared types ─────────────────────────────────────────────────────────────

// Real backend task list response shape from GET /tasks
export interface TaskListResponse {
  tasks: BackendTask[];
  total: number;
  page: number;
  page_size: number;
}

// Real backend task shape from GET /tasks/{id}
// state field holds the task lifecycle state; progress 0-100
export interface BackendTask {
  task_id?: string;
  state?: string;
  progress?: number;
  // Videos produced by the task — relative paths usable with /stream/{path} and /download/{path}
  videos?: string[];
  combined_videos?: string[];
  // Log lines ring buffer
  log_lines?: string[];
  // Forwarded error message (when state === "failed")
  error?: string;
  [key: string]: unknown;
}

// Convenience alias kept for components that import TaskStatus
export type TaskStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";

// Legacy Task shape — kept for backward compatibility in components that
// have not yet been updated. Use BackendTask for new code.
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

// ─── Real request/response types (matching backend schema.py) ─────────────────

// POST /api/v1/videos — TaskVideoRequest (extends VideoParams)
export interface TaskVideoRequest {
  // Required
  video_subject: string;
  // Optional VideoParams fields
  video_script?: string;
  video_terms?: string | string[];
  video_aspect?: "9:16" | "16:9" | "1:1";
  video_concat_mode?: "random" | "sequential";
  video_clip_duration?: number;
  video_count?: number;
  video_source?: string;
  style_prompt?: string;
  image_provider?: string;
  animate_provider?: string;
  music_mode?: string;
  music_prompt?: string;
  custom_audio_file?: string;
  video_language?: string;
  voice_name?: string;
  voice_volume?: number;
  voice_rate?: number;
  bgm_type?: string;
  bgm_file?: string;
  bgm_volume?: number;
  subtitle_enabled?: boolean;
  subtitle_position?: string;
  font_name?: string;
  text_fore_color?: string;
  text_background_color?: boolean | string;
  font_size?: number;
  stroke_color?: string;
  stroke_width?: number;
  n_threads?: number;
  paragraph_number?: number;
  video_script_prompt?: string;
  custom_system_prompt?: string;
  // Made-up content: skip Wikipedia grounding, use the creative story prompt
  fiction?: boolean;
  // Genre passthrough (scopes per-genre prompt overrides + resolves style)
  genre_id?: string;
}

// POST /api/v1/scripts
export interface ScriptGenerateRequest {
  video_subject: string;
  video_language?: string;
  paragraph_number?: number;
  video_script_prompt?: string;
  custom_system_prompt?: string;
}

export interface ScriptGenerateResponse {
  video_script: string;
}

// POST /api/v1/terms
export interface TermsRequest {
  video_subject: string;
  video_script: string;
  amount?: number;
}

export interface TermsResponse {
  video_terms: string[];
}

// POST /api/v1/social-metadata
export interface SocialMetadataRequest {
  video_subject: string;
  video_script?: string;
  language?: string;
  platform?: string;
}

export interface SocialMetadataResponse {
  title: string;
  description: string;
  hashtags: string[];
}

// GET /api/v1/voices
export interface VoiceItem {
  name: string;
  display_name: string;
  gender?: string;
  tts_server: string;
}

// POST /api/v1/voices/preview
export interface VoicePreviewRequest {
  voice_name: string;
  text?: string;
  voice_rate?: number;
  voice_volume?: number;
}

// GET /api/v1/llm/providers
export interface LlmProvider {
  id: string;
  display_name: string;
  required_fields: string[];
}

// GET + PUT /api/v1/config
// The safe config view is a nested object; callers treat it as a plain dict
export type AppConfig = Record<string, unknown> & {
  app?: Record<string, unknown>;
  whisper?: Record<string, unknown>;
  proxy?: Record<string, unknown>;
  azure?: Record<string, unknown>;
  siliconflow?: Record<string, unknown>;
  telegram?: Record<string, unknown>;
  ui?: Record<string, unknown>;
};

// PUT /api/v1/config body
export interface ConfigUpdateBody {
  updates: Record<string, unknown>;
}

// POST /api/v1/uploads — returns {file_path: string}
export interface UploadResult {
  file_path: string;
}

// GET + PUT /api/v1/prompts
export interface PromptEntry {
  name?: string;
  template: string;
  variables?: string[];
  default_model?: string;
  overridden?: boolean;
  genre_overridden?: boolean;
  global_overridden?: boolean;
  model?: string;
}

export interface PromptStepPatch {
  template?: string;
  model?: string;
}

// PUT body: {overrides: {[step]: {template?, model?}}}
export interface PromptsUpdateBody {
  overrides: Record<string, PromptStepPatch>;
}

// POST /api/v1/advisor
export interface AdvisorRequestBody {
  context: Record<string, unknown>;
  question?: string;
}

export interface AdvisorResult {
  suggestions: string[];
  warnings: string[];
}

// GET /api/v1/ollama/models
export interface OllamaModelItem {
  id: string;
  name: string;
}

// POST /api/v1/topics
export interface TopicsRequestBody {
  niche: string;
  count?: number;
  language?: string;
}

export interface TopicsResult {
  topics: string[];
}

// GET /api/v1/youtube/status
export interface YouTubeStatusResult {
  configured: boolean;
  authorized: boolean;
}

// POST /api/v1/youtube/upload
export interface YouTubeUploadRequest {
  task_id: string;
  title: string;
  description?: string;
  tags?: string[];
  privacy_status?: "public" | "private" | "unlisted";
  publish_at?: string;
}

export interface YouTubeUploadResult {
  youtube_url: string;
  video_id: string;
}

// POST /api/v1/batch
export interface BatchRequest {
  subjects?: string[];
  params?: Record<string, unknown>;
}

export interface BatchStartResult {
  batch_id: string;
}

// GET /api/v1/batch/{id}
export interface BatchStatusResult {
  batch_id: string;
  state: string;
  progress: number;
  results: unknown[];
  error?: string | null;
}

// GET /api/v1/musics
export interface MusicFile {
  name: string;
  size: number;
  file: string;
}

// GET /api/v1/video_materials
export interface VideoMaterialFile {
  name: string;
  size: number;
  file: string;
}

// POST /api/v1/tasks/{id}/translate
export interface TranslateStartRequest {
  languages?: string[];
  script_en?: string;
  voice_name?: string;
  style_prompt?: string;
  aspect?: string;
}

export interface TranslateStartResult {
  job_id: string;
}

// GET /api/v1/translate/{job_id}
export interface TranslateJobStatus {
  job_id: string;
  task_id: string;
  status: string;
  progress: number;
  languages?: string[];
  results: Record<string, unknown>;
  error?: string | null;
}

// Genres
export interface Genre {
  id: string;
  name: string;
  aspect: string;
  style_prompt: string;
  defaults: Record<string, unknown>;
  builtin?: boolean;
}

export interface GenreCreateRequest {
  id: string;
  name: string;
  aspect?: string;
  style_prompt?: string;
  defaults?: Record<string, unknown>;
}

export interface GenreUpdateRequest {
  name?: string;
  aspect?: string;
  style_prompt?: string;
  defaults?: Record<string, unknown>;
}

// Font
export interface FontInfo {
  name: string;
  filename?: string;
  preview_url?: string;
}

// Convenience types retained for components that have not yet migrated
export interface TopicGenerateRequest {
  niche: string;
  count?: number;
  language?: string;
}

export interface TopicGenerateResponse {
  topics: string[];
}

// ─── API methods ──────────────────────────────────────────────────────────────

// Tasks
export const tasksApi = {
  // GET /api/v1/tasks?page=1&page_size=20
  list: (page = 1, page_size = 20): Promise<BackendEnvelope<TaskListResponse>> =>
    request(`/tasks?page=${page}&page_size=${page_size}`),

  // GET /api/v1/tasks/{id}
  get: (id: string): Promise<BackendEnvelope<BackendTask>> =>
    request(`/tasks/${id}`),

  // POST /api/v1/videos  (NOT /tasks)
  create: (params: TaskVideoRequest): Promise<BackendEnvelope<{ task_id: string }>> =>
    request("/videos", { method: "POST", body: JSON.stringify(params) }),

  // DELETE /api/v1/tasks/{id}
  delete: (id: string): Promise<BackendEnvelope<null>> =>
    request(`/tasks/${id}`, { method: "DELETE" }),
};

// Signed media URLs — <video>/<a> cannot send the X-Api-Key header.
export const mediaApi = {
  token: (path: string): Promise<BackendEnvelope<{ url: string }>> =>
    request("/media-token", { method: "POST", body: JSON.stringify({ path }) }),
};

// Scripts
export const scriptsApi = {
  // POST /api/v1/scripts
  generate: (body: ScriptGenerateRequest): Promise<BackendEnvelope<ScriptGenerateResponse>> =>
    request("/scripts", { method: "POST", body: JSON.stringify(body) }),
};

// Terms
export const termsApi = {
  // POST /api/v1/terms
  extract: (body: TermsRequest): Promise<BackendEnvelope<TermsResponse>> =>
    request("/terms", { method: "POST", body: JSON.stringify(body) }),
};

// Social metadata
export const socialMetadataApi = {
  // POST /api/v1/social-metadata
  generate: (body: SocialMetadataRequest): Promise<BackendEnvelope<SocialMetadataResponse>> =>
    request("/social-metadata", { method: "POST", body: JSON.stringify(body) }),
};

// Voices
export const voicesApi = {
  // GET /api/v1/voices
  list: (): Promise<BackendEnvelope<{ voices: VoiceItem[] }>> =>
    request("/voices"),

  // POST /api/v1/voices/preview — returns audio/mpeg blob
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
  // GET /api/v1/fonts
  list: (): Promise<BackendEnvelope<{ fonts: string[] }>> =>
    request("/fonts"),
};

// LLM Providers
export const llmApi = {
  // GET /api/v1/llm/providers
  providers: (): Promise<BackendEnvelope<{ providers: LlmProvider[] }>> =>
    request("/llm/providers"),
};

// Config
export const configApi = {
  // GET /api/v1/config
  get: (): Promise<BackendEnvelope<AppConfig>> =>
    request("/config"),

  // PUT /api/v1/config — body must be {updates: {...}}
  put: (updates: Record<string, unknown>): Promise<BackendEnvelope<AppConfig>> =>
    request("/config", { method: "PUT", body: JSON.stringify({ updates }) }),
};

// Uploads
export const uploadsApi = {
  // POST /api/v1/uploads — multipart; returns {file_path}
  upload: (file: File): Promise<BackendEnvelope<UploadResult>> => {
    const fd = new FormData();
    fd.append("file", file);
    const key = getApiKey();
    return fetch(`${BASE}/uploads`, {
      method: "POST",
      headers: key ? { "X-Api-Key": key } : {},
      body: fd,
    }).then(async (r) => {
      if (r.status === 401) { signalUnauthorized(); throw new ApiError(401, null); }
      if (!r.ok) throw new ApiError(r.status, await r.json());
      return r.json() as Promise<BackendEnvelope<UploadResult>>;
    });
  },
};

// Prompts
export const promptsApi = {
  // GET /api/v1/prompts[?genre_id=]
  list: (genreId?: string): Promise<BackendEnvelope<Record<string, PromptEntry>>> =>
    request(genreId ? `/prompts?genre_id=${encodeURIComponent(genreId)}` : "/prompts"),

  // PUT /api/v1/prompts[?genre_id=] — body: {overrides: {[step]: {template?, model?}}}
  put: (
    overrides: Record<string, PromptStepPatch>,
    genreId?: string,
  ): Promise<BackendEnvelope<Record<string, PromptEntry>>> =>
    request(genreId ? `/prompts?genre_id=${encodeURIComponent(genreId)}` : "/prompts", {
      method: "PUT",
      body: JSON.stringify({ overrides }),
    }),

  // POST /api/v1/prompts/preview — run one template through the LLM (optionally per-genre)
  preview: (
    step: string,
    variables: Record<string, string>,
    genreId?: string,
  ): Promise<BackendEnvelope<{ prompt: string; output: string }>> =>
    request("/prompts/preview", {
      method: "POST",
      body: JSON.stringify({ step, variables, genre_id: genreId }),
    }),
};

// Advisor
export const advisorApi = {
  // POST /api/v1/advisor — body: {context, question?}
  // For initial advice: pass form state as context, no question.
  // For follow-up chat: pass same context plus question string.
  advise: (context: Record<string, unknown>, question?: string): Promise<BackendEnvelope<AdvisorResult>> =>
    request("/advisor", {
      method: "POST",
      body: JSON.stringify({ context, question: question ?? undefined }),
    }),
};

// Ollama
export const ollamaApi = {
  // GET /api/v1/ollama/models
  models: (): Promise<BackendEnvelope<{ models: OllamaModelItem[]; source: string }>> =>
    request("/ollama/models"),
};

// Topics — POST only (no GET /topics in backend)
export const topicGenerateApi = {
  // POST /api/v1/topics — niche is required
  generate: (body: TopicGenerateRequest): Promise<BackendEnvelope<TopicsResult>> =>
    request("/topics", { method: "POST", body: JSON.stringify(body) }),
};

// YouTube
export const youtubeApi = {
  // GET /api/v1/youtube/status
  status: (): Promise<BackendEnvelope<YouTubeStatusResult>> =>
    request("/youtube/status"),

  // POST /api/v1/youtube/upload
  upload: (body: YouTubeUploadRequest): Promise<BackendEnvelope<YouTubeUploadResult>> =>
    request("/youtube/upload", { method: "POST", body: JSON.stringify(body) }),
};

// Batch
export const batchApi = {
  // POST /api/v1/batch
  create: (body: BatchRequest): Promise<BackendEnvelope<BatchStartResult>> =>
    request("/batch", { method: "POST", body: JSON.stringify(body) }),

  // GET /api/v1/batch/{id}
  get: (id: string): Promise<BackendEnvelope<BatchStatusResult>> =>
    request(`/batch/${id}`),
};

// Music (BGM)
export const musicsApi = {
  // GET /api/v1/musics
  list: (): Promise<BackendEnvelope<{ files: MusicFile[] }>> =>
    request("/musics"),

  // POST /api/v1/musics — multipart file upload
  upload: (file: File): Promise<BackendEnvelope<{ file: string }>> => {
    const fd = new FormData();
    fd.append("file", file);
    const key = getApiKey();
    return fetch(`${BASE}/musics`, {
      method: "POST",
      headers: key ? { "X-Api-Key": key } : {},
      body: fd,
    }).then(async (r) => {
      if (r.status === 401) { signalUnauthorized(); throw new ApiError(401, null); }
      if (!r.ok) throw new ApiError(r.status, await r.json());
      return r.json() as Promise<BackendEnvelope<{ file: string }>>;
    });
  },
};

// Video materials
export const videoMaterialsApi = {
  // GET /api/v1/video_materials — no keyword filter on backend
  list: (): Promise<BackendEnvelope<{ files: VideoMaterialFile[] }>> =>
    request("/video_materials"),

  // POST /api/v1/video_materials — multipart file upload
  upload: (file: File): Promise<BackendEnvelope<{ file: string }>> => {
    const fd = new FormData();
    fd.append("file", file);
    const key = getApiKey();
    return fetch(`${BASE}/video_materials`, {
      method: "POST",
      headers: key ? { "X-Api-Key": key } : {},
      body: fd,
    }).then(async (r) => {
      if (r.status === 401) { signalUnauthorized(); throw new ApiError(401, null); }
      if (!r.ok) throw new ApiError(r.status, await r.json());
      return r.json() as Promise<BackendEnvelope<{ file: string }>>;
    });
  },
};

// Translate
export const translateApi = {
  // POST /api/v1/tasks/{taskId}/translate — returns {job_id}
  start: (taskId: string, body: TranslateStartRequest): Promise<BackendEnvelope<TranslateStartResult>> =>
    request(`/tasks/${taskId}/translate`, { method: "POST", body: JSON.stringify(body) }),

  // GET /api/v1/translate/{jobId}
  getStatus: (jobId: string): Promise<BackendEnvelope<TranslateJobStatus>> =>
    request(`/translate/${jobId}`),
};

// Genres
export const genresApi = {
  // GET /api/v1/genres
  list: (): Promise<BackendEnvelope<Genre[]>> =>
    request("/genres"),

  // POST /api/v1/genres
  create: (body: GenreCreateRequest): Promise<BackendEnvelope<Genre>> =>
    request("/genres", { method: "POST", body: JSON.stringify(body) }),

  // PUT /api/v1/genres/{id}
  update: (id: string, body: GenreUpdateRequest): Promise<BackendEnvelope<Genre>> =>
    request(`/genres/${id}`, { method: "PUT", body: JSON.stringify(body) }),

  // DELETE /api/v1/genres/{id}
  delete: (id: string): Promise<BackendEnvelope<null>> =>
    request(`/genres/${id}`, { method: "DELETE" }),
};

// Stream / download helpers — build URLs from task result paths
// task.videos[] contains paths relative to the tasks directory;
// pass them directly to /stream/{path} and /download/{path}
export function buildStreamUrl(taskFilePath: string): string {
  // If already a full URL (http/https), return as-is
  if (taskFilePath.startsWith("http://") || taskFilePath.startsWith("https://")) {
    return taskFilePath;
  }
  // Strip leading slash if present; backend path param is path-typed
  const clean = taskFilePath.replace(/^\/+/, "");
  return `/api/v1/stream/${clean}`;
}

export function buildDownloadUrl(taskFilePath: string): string {
  if (taskFilePath.startsWith("http://") || taskFilePath.startsWith("https://")) {
    return taskFilePath;
  }
  const clean = taskFilePath.replace(/^\/+/, "");
  return `/api/v1/download/${clean}`;
}

// System
export interface SystemStatus {
  api: boolean;
  tunnel: boolean;
  image_model?: string;
  veo_model?: string;
  video_source?: string;
  telegram_enabled?: boolean;
  telegram_running?: boolean;
  providers?: Record<string, boolean>;
}

export const systemApi = {
  // POST /api/v1/shutdown — auth-protected; server exits shortly after 200
  shutdown: (): Promise<BackendEnvelope<{ ok: boolean }>> =>
    request("/shutdown", { method: "POST" }),

  // GET /api/v1/system/status — health snapshot for the WebUI status indicator
  status: (): Promise<BackendEnvelope<SystemStatus>> =>
    request("/system/status"),
};
