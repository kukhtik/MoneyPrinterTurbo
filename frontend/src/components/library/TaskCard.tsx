import { useState, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import {
  IconVideo,
  IconTrash,
  IconDownload,
  IconPlayerPlay,
  IconRefresh,
  IconLoader2,
  IconX,
  IconLanguage,
} from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  translateApi,
  buildStreamUrl,
  buildDownloadUrl,
  type BackendTask,
} from "@/lib/api";
import { useSignedMediaUrl } from "@/lib/useSignedMedia";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface TaskCardProps {
  task: BackendTask;
  onDelete: (id: string) => void;
}

type BadgeVariant = "default" | "success" | "warning" | "danger" | "neutral" | "outline";

// ─── State mapping ────────────────────────────────────────────────────────────

function getBadgeVariant(state: string): BadgeVariant {
  switch (state) {
    case "-1":
    case "failed":
      return "danger";
    case "1":
    case "completed":
      return "success";
    case "4":
    case "processing":
    case "running":
      return "warning";
    case "pending":
    case "cancelled":
      return "neutral";
    default:
      return "neutral";
  }
}

function getStatusLabel(state: string, t: (key: string, opts?: Record<string, unknown>) => string): string {
  switch (state) {
    case "-1":
    case "failed":
      return t("common.status.failed");
    case "1":
    case "completed":
      return t("common.status.completed");
    case "4":
    case "processing":
      return t("common.status.processing");
    case "running":
      return t("common.status.running", { defaultValue: t("common.status.processing") });
    case "pending":
      return t("common.status.pending");
    case "cancelled":
      return t("common.status.cancelled");
    default:
      return state;
  }
}

function isActiveState(state: string): boolean {
  return (
    state === "4" ||
    state === "processing" ||
    state === "running" ||
    state === "pending"
  );
}

function isCompletedState(state: string): boolean {
  return state === "1" || state === "completed";
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function getRelativeDate(createdAt: unknown): string {
  if (!createdAt || typeof createdAt !== "string") return "";
  const date = new Date(createdAt);
  if (isNaN(date.getTime())) return "";
  const diffMs = Date.now() - date.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return "только что";
  if (diffMin < 60) return `${diffMin} мин. назад`;
  const diffH = Math.floor(diffMin / 60);
  if (diffH < 24) return `${diffH} ч. назад`;
  const diffD = Math.floor(diffH / 24);
  return `${diffD} д. назад`;
}

function getSubject(task: BackendTask): string {
  const direct = task.video_subject;
  if (typeof direct === "string" && direct.trim()) return direct.trim();
  const params = task.params as Record<string, unknown> | undefined;
  const subject = params?.["video_subject"];
  if (typeof subject === "string" && subject.trim()) return subject.trim();
  return (task.task_id as string | undefined) ?? "—";
}

function getVideos(task: BackendTask): string[] {
  const combined = task.combined_videos as string[] | undefined;
  if (combined && combined.length > 0) return combined;
  const videos = task.videos as string[] | undefined;
  if (videos && videos.length > 0) return videos;
  return [];
}

// ─── Video Preview Modal ──────────────────────────────────────────────────────

interface VideoModalProps {
  src: string;
  onClose: () => void;
}

function VideoModal({ src, onClose }: VideoModalProps) {
  const { t } = useTranslation();
  const overlayRef = useRef<HTMLDivElement>(null);

  // Close on backdrop click
  function handleOverlayClick(e: React.MouseEvent<HTMLDivElement>) {
    if (e.target === overlayRef.current) onClose();
  }

  // Close on Escape
  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
    <div
      ref={overlayRef}
      role="dialog"
      aria-modal="true"
      aria-label={t("library.videoPreview")}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80"
      onClick={handleOverlayClick}
    >
      <div className="relative w-full max-w-3xl mx-4">
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={t("common.close")}
          className="absolute -top-10 right-0 text-white hover:text-white"
          onClick={onClose}
        >
          <IconX size={18} />
        </Button>
        <video
          src={src}
          controls
          autoPlay
          className="w-full rounded-lg bg-black"
        />
      </div>
    </div>
  );
}

// ─── TaskCard ─────────────────────────────────────────────────────────────────

export function TaskCard({ task, onDelete }: TaskCardProps) {
  const { t } = useTranslation();

  // Backend returns state as a number (1, 4, -1); helpers compare strings.
  const state = task.state === undefined || task.state === null
    ? "pending"
    : String(task.state);
  const progress = (task.progress as number | undefined) ?? 0;
  const taskId = (task.task_id as string | undefined) ?? "";
  const createdAt = (task as Record<string, unknown>).created_at as string | undefined;

  const videos = getVideos(task);
  const firstVideoPath = videos.length > 0 ? videos[0] : null;
  const streamUrl = firstVideoPath ? buildStreamUrl(firstVideoPath) : null;
  const downloadUrl = firstVideoPath ? buildDownloadUrl(firstVideoPath) : null;
  const signedStreamUrl = useSignedMediaUrl(streamUrl);
  const signedDownloadUrl = useSignedMediaUrl(downloadUrl);

  const badgeVariant = getBadgeVariant(state);
  const statusLabel = getStatusLabel(state, t);
  const isActive = isActiveState(state);
  const isCompleted = isCompletedState(state);

  // Video modal state
  const [showModal, setShowModal] = useState(false);

  // Translate feature state
  const [translateJobId, setTranslateJobId] = useState<string | null>(null);
  const [translateStatus, setTranslateStatus] = useState<string | null>(null);
  const [translateProgress, setTranslateProgress] = useState(0);
  const [translateError, setTranslateError] = useState<string | null>(null);
  const [isStartingTranslate, setIsStartingTranslate] = useState(false);

  const isTranslating =
    translateJobId !== null &&
    translateStatus !== "completed" &&
    translateStatus !== "failed";

  const isTranslateDone = translateStatus === "completed";
  const isTranslateFailed = translateStatus === "failed";

  // Poll translate job status
  useEffect(() => {
    if (!translateJobId || !isTranslating) return;

    const intervalId = setInterval(async () => {
      try {
        const res = await translateApi.getStatus(translateJobId);
        const jobStatus = res.data;
        setTranslateStatus(jobStatus.status);
        setTranslateProgress(jobStatus.progress ?? 0);
        if (jobStatus.error) {
          setTranslateError(jobStatus.error);
        }
        if (jobStatus.status === "completed" || jobStatus.status === "failed") {
          clearInterval(intervalId);
        }
      } catch (err) {
        setTranslateError(
          err instanceof Error ? err.message : t("library.translateError")
        );
        clearInterval(intervalId);
      }
    }, 2000);

    return () => clearInterval(intervalId);
  }, [translateJobId, isTranslating, t]);

  async function handleTranslate() {
    if (!taskId || isStartingTranslate || isTranslating) return;
    setIsStartingTranslate(true);
    setTranslateError(null);
    setTranslateStatus(null);
    setTranslateProgress(0);
    setTranslateJobId(null);
    try {
      const res = await translateApi.start(taskId, {});
      setTranslateJobId(res.data.job_id);
      setTranslateStatus("processing");
    } catch (err) {
      setTranslateError(
        err instanceof Error ? err.message : t("library.translateError")
      );
    } finally {
      setIsStartingTranslate(false);
    }
  }

  function handleDelete() {
    if (!taskId) return;
    if (window.confirm(t("library.deleteConfirm"))) {
      onDelete(taskId);
    }
  }

  return (
    <>
      {showModal && signedStreamUrl && (
        <VideoModal src={signedStreamUrl} onClose={() => setShowModal(false)} />
      )}

      <Card className="border border-border bg-surface">
        <CardContent className="flex items-start gap-4 p-4">
          {/* Thumbnail */}
          <div className="shrink-0 w-36 h-24 rounded-md overflow-hidden bg-border flex items-center justify-center text-text-muted">
            {signedStreamUrl ? (
              <video
                src={signedStreamUrl}
                muted
                className="w-full h-full object-cover"
                preload="metadata"
              />
            ) : (
              <IconVideo size={28} aria-label={t("library.noVideosYet")} />
            )}
          </div>

          {/* Body */}
          <div className="flex flex-col gap-2 flex-1 min-w-0">
            {/* Title + status */}
            <div className="flex items-center gap-2 flex-wrap">
              <span className="truncate text-sm font-semibold text-text flex-1 min-w-0">
                {getSubject(task)}
              </span>
              <Badge variant={badgeVariant} className="shrink-0 flex items-center gap-1">
                {isActive && <IconLoader2 size={10} className="animate-spin" />}
                {statusLabel}
              </Badge>
            </div>

            {/* Progress bar when active */}
            {isActive && (
              <div
                className="h-1.5 w-full rounded-full bg-border overflow-hidden"
                role="progressbar"
                aria-valuenow={progress}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="h-full bg-accent rounded-full transition-all duration-500"
                  style={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
                />
              </div>
            )}

            {/* Error */}
            {(task.error as string | undefined) && (
              <span className="text-xs text-danger line-clamp-2">
                {task.error as string}
              </span>
            )}

            {/* Relative date */}
            {createdAt && (
              <span className="text-xs text-text-muted">
                {getRelativeDate(createdAt)}
              </span>
            )}

            {/* Translate section */}
            {isCompleted && (
              <div className="flex flex-col gap-1">
                {/* Translate progress bar */}
                {isTranslating && (
                  <div className="flex items-center gap-2">
                    <div
                      className="h-1 flex-1 rounded-full bg-border overflow-hidden"
                      role="progressbar"
                      aria-valuenow={translateProgress}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <div
                        className="h-full bg-accent rounded-full transition-all duration-500"
                        style={{ width: `${Math.max(0, Math.min(100, translateProgress))}%` }}
                      />
                    </div>
                    <span className="text-xs text-text-muted shrink-0">
                      {t("library.translating")}
                    </span>
                  </div>
                )}

                {/* Translate done */}
                {isTranslateDone && (
                  <span className="text-xs text-success">{t("library.translateDone")}</span>
                )}

                {/* Translate error */}
                {(isTranslateFailed || translateError) && (
                  <span className="text-xs text-danger">
                    {translateError ?? t("library.translateError")}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Actions */}
          <div className="flex flex-col gap-1 shrink-0">
            {/* Play */}
            {isCompleted && streamUrl && (
              <Button
                variant="outline"
                size="icon-sm"
                aria-label={t("library.play")}
                onClick={() => setShowModal(true)}
              >
                <IconPlayerPlay size={14} />
              </Button>
            )}

            {/* Download */}
            {isCompleted && signedDownloadUrl && (
              <Button
                variant="outline"
                size="icon-sm"
                aria-label={t("common.download")}
                onClick={() => window.open(signedDownloadUrl, "_blank")}
              >
                <IconDownload size={14} />
              </Button>
            )}

            {/* Translate all */}
            {isCompleted && (
              <Button
                variant="outline"
                size="icon-sm"
                aria-label={t("library.translateAll")}
                onClick={handleTranslate}
                disabled={isStartingTranslate || isTranslating}
              >
                {isStartingTranslate || isTranslating ? (
                  <IconLoader2 size={14} className="animate-spin" />
                ) : (
                  <IconLanguage size={14} />
                )}
              </Button>
            )}

            {/* Re-run */}
            <Link
              to="/"
              aria-label={t("library.rerun")}
              className="inline-flex h-7 w-7 items-center justify-center rounded bg-transparent text-text hover:bg-surface transition-colors"
            >
              <IconRefresh size={14} />
            </Link>

            {/* Delete */}
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t("common.delete")}
              className="text-text-muted hover:text-danger"
              onClick={handleDelete}
            >
              <IconTrash size={14} />
            </Button>
          </div>
        </CardContent>
      </Card>
    </>
  );
}
