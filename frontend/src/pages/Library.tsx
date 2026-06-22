import { useTranslation } from "react-i18next";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  IconVideo,
  IconTrash,
  IconRefresh,
  IconDownload,
  IconLoader2,
} from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { tasksApi, buildStreamUrl, buildDownloadUrl, type BackendTask } from "@/lib/api";
import { cn } from "@/lib/utils";

// TODO: Implement full Library view:
//   - Infinite scroll / pagination (tasksApi.list page / page_size params)
//   - Task card with: thumbnail preview, video player modal, progress bar
//   - Real-time status polling for in-progress tasks (useQuery refetchInterval)
//   - Live log stream panel (WebSocket or SSE on /tasks/{id}/logs)
//   - Translate button → translateApi.start modal
//   - YouTube upload button → youtubeApi.upload
//   - Social metadata generation → socialMetadataApi.generate
//   - Batch job view → batchApi.get with sub-task list
//   - Filter by status, date range

type BadgeVariant = "default" | "success" | "warning" | "danger" | "neutral";

const STATE_BADGE: Record<string, BadgeVariant> = {
  pending: "neutral",
  processing: "warning",
  running: "warning",
  completed: "success",
  failed: "danger",
  cancelled: "neutral",
};

function taskLabel(task: BackendTask): string {
  // Try to surface the video subject from stored params
  const params = task.params as Record<string, unknown> | undefined;
  return (params?.["video_subject"] as string | undefined) ?? (task.task_id as string | undefined) ?? "—";
}

function TaskCard({ task, onDelete }: { task: BackendTask; onDelete: (id: string) => void }) {
  const { t } = useTranslation();
  const state: string = (task.state as string | undefined) ?? "pending";
  const progress: number = (task.progress as number | undefined) ?? 0;
  const taskId: string = (task.task_id as string | undefined) ?? "";

  const videoPath = task.videos && (task.videos as string[]).length > 0 ? (task.videos as string[])[0] : null;
  const downloadUrl = videoPath ? buildDownloadUrl(videoPath) : null;

  const badgeVariant: BadgeVariant = STATE_BADGE[state] ?? "neutral";
  const isActive = state === "pending" || state === "processing" || state === "running";

  return (
    <Card className="flex flex-col gap-2">
      <CardContent className="flex items-start gap-4 pt-4">
        {/* Thumbnail placeholder */}
        <div className="h-16 w-28 shrink-0 rounded bg-border flex items-center justify-center text-text-muted">
          <IconVideo size={24} />
        </div>

        <div className="flex flex-1 flex-col gap-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="truncate text-sm font-medium text-text">
              {taskLabel(task)}
            </span>
            <Badge variant={badgeVariant}>
              {isActive && (
                <IconLoader2 size={10} className="animate-spin" />
              )}
              {t(`common.status.${state}`, { defaultValue: state })}
            </Badge>
          </div>

          {/* Progress bar */}
          {isActive && (
            <div className="h-1.5 w-full rounded-full bg-border overflow-hidden">
              <div
                className="h-full bg-accent transition-all duration-500 rounded-full"
                style={{ width: `${progress}%` }}
              />
            </div>
          )}

          {(task.error as string | undefined) && (
            <span className="text-xs text-danger truncate">{task.error as string}</span>
          )}
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 shrink-0">
          {state === "completed" && downloadUrl && (
            <Button
              variant="outline"
              size="icon-sm"
              asChild={false}
              onClick={() => window.open(downloadUrl, "_blank")}
              aria-label={t("common.download")}
            >
              <IconDownload size={14} />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => {
              if (window.confirm(t("library.deleteConfirm"))) {
                onDelete(taskId);
              }
            }}
            aria-label={t("common.delete")}
            className="text-text-muted hover:text-danger"
          >
            <IconTrash size={14} />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

export default function Library() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  // GET /api/v1/tasks?page=1&page_size=50
  // Returns BackendEnvelope<{tasks, total, page, page_size}>
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["tasks"],
    queryFn: () => tasksApi.list(1, 50),
    refetchInterval: (query) => {
      const tasks: BackendTask[] = query.state.data?.data?.tasks ?? [];
      const hasActive = tasks.some((task) => {
        const s = task.state as string | undefined;
        return s === "pending" || s === "processing" || s === "running";
      });
      return hasActive ? 3000 : false;
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.delete(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["tasks"] }),
  });

  // Unwrap from backend envelope
  const tasks: BackendTask[] = data?.data?.tasks ?? [];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-text">{t("library.title")}</h1>
        <Button variant="outline" size="sm" onClick={() => void refetch()}>
          <IconRefresh size={14} />
          {t("common.retry")}
        </Button>
      </div>

      {isLoading && (
        <div className="flex items-center justify-center py-16 text-text-muted">
          <IconLoader2 size={24} className="animate-spin mr-2" />
          {t("common.loading")}
        </div>
      )}

      {isError && (
        <div className="py-8 text-center text-sm text-danger">
          {t("common.error")}
        </div>
      )}

      {!isLoading && !isError && tasks.length === 0 && (
        <div
          className={cn(
            "flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border py-16 text-text-muted",
          )}
        >
          <IconVideo size={32} />
          <p className="text-sm">{t("library.empty")}</p>
        </div>
      )}

      {tasks.length > 0 && (
        <div className="flex flex-col gap-3">
          {tasks.map((task, i) => (
            <TaskCard
              key={(task.task_id as string | undefined) ?? i}
              task={task}
              onDelete={(id) => deleteMutation.mutate(id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
