import * as React from "react";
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
import { tasksApi, type Task, type TaskStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

// TODO: Implement full Library view:
//   - Infinite scroll / pagination (tasksApi.list page param)
//   - Task card with: thumbnail preview, video player modal, progress bar
//   - Real-time status polling for in-progress tasks (useQuery refetchInterval)
//   - Live log stream panel (WebSocket or SSE on /tasks/{id}/logs)
//   - Translate button → translateApi.translate modal
//   - YouTube upload button → youtubeApi.upload
//   - Social metadata generation → socialMetadataApi.generate
//   - Batch job view → batchApi.get with sub-task list
//   - Filter by status, date range

const STATUS_BADGE: Record<TaskStatus, "default" | "success" | "warning" | "danger" | "neutral"> = {
  pending: "neutral",
  processing: "warning",
  completed: "success",
  failed: "danger",
  cancelled: "neutral",
};

function TaskCard({ task, onDelete }: { task: Task; onDelete: (id: string) => void }) {
  const { t } = useTranslation();
  const status = task.status;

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
              {(task.params.video_subject as string | undefined) ?? task.id}
            </span>
            <Badge variant={STATUS_BADGE[status]}>
              {status === "processing" && (
                <IconLoader2 size={10} className="animate-spin" />
              )}
              {t(`common.status.${status}`)}
            </Badge>
          </div>

          {/* Progress bar */}
          {status === "processing" && (
            <div className="h-1.5 w-full rounded-full bg-border overflow-hidden">
              <div
                className="h-full bg-accent transition-all duration-500 rounded-full"
                style={{ width: `${task.progress}%` }}
              />
            </div>
          )}

          <span className="text-xs text-text-muted">
            {new Date(task.created_at).toLocaleString()}
          </span>

          {task.error && (
            <span className="text-xs text-danger truncate">{task.error}</span>
          )}
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 shrink-0">
          {status === "completed" && task.result?.video_url && (
            <Button
              variant="outline"
              size="icon-sm"
              asChild={false}
              onClick={() => window.open(task.result!.video_url, "_blank")}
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
                onDelete(task.id);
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

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["tasks"],
    queryFn: () => tasksApi.list(1, 50),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      const hasActive = items.some(
        (t) => t.status === "pending" || t.status === "processing",
      );
      return hasActive ? 3000 : false;
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.delete(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["tasks"] }),
  });

  const tasks = data?.items ?? [];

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
          {tasks.map((task) => (
            <TaskCard
              key={task.id}
              task={task}
              onDelete={(id) => deleteMutation.mutate(id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
