import * as React from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  IconCheck,
  IconLoader2,
  IconCircle,
  IconAlertCircle,
  IconDownload,
  IconRefresh,
} from "@tabler/icons-react";
import { tasksApi, translateApi, type TaskStatus } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const TERMINAL_STATUSES: TaskStatus[] = ["completed", "failed", "cancelled"];

function isTerminal(status: TaskStatus | undefined): boolean {
  return status !== undefined && TERMINAL_STATUSES.includes(status);
}

interface Stage {
  key: string;
  label: string;
  order: number;
}

const STAGES: Stage[] = [
  { key: "pending", label: "pending", order: 0 },
  { key: "script", label: "script", order: 1 },
  { key: "media", label: "media", order: 2 },
  { key: "audio", label: "audio", order: 3 },
  { key: "render", label: "render", order: 4 },
  { key: "done", label: "done", order: 5 },
];

function getStageOrder(status: TaskStatus, progress: number): number {
  if (status === "completed") return 5;
  if (status === "failed" || status === "cancelled") return -1;
  if (progress < 20) return 0;
  if (progress < 40) return 1;
  if (progress < 60) return 2;
  if (progress < 80) return 3;
  return 4;
}

interface LivePanelProps {
  taskId: string | null;
  onReset: () => void;
}

export function LivePanel({ taskId, onReset }: LivePanelProps) {
  const { t } = useTranslation();
  const logsRef = React.useRef<HTMLDivElement>(null);

  const { data: task } = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => tasksApi.get(taskId!),
    enabled: taskId !== null,
    refetchInterval: (query) =>
      isTerminal(query.state.data?.status) ? false : 2000,
  });

  const translateMutation = useMutation({
    mutationFn: () =>
      translateApi.translate(taskId!, { target_language: "all" }),
  });

  // Auto-scroll logs
  React.useEffect(() => {
    if (logsRef.current) {
      logsRef.current.scrollTop = logsRef.current.scrollHeight;
    }
  }, [task?.logs]);

  if (!taskId) {
    return (
      <div className="flex h-48 items-center justify-center rounded-lg border border-dashed border-border text-sm text-text-muted">
        {t("create.livePlaceholder")}
      </div>
    );
  }

  if (!task) {
    return (
      <div className="flex h-48 items-center justify-center">
        <IconLoader2 size={20} className="animate-spin text-text-muted" />
      </div>
    );
  }

  const currentStageOrder = getStageOrder(task.status, task.progress);

  const videoUrl = task.result?.video_url;
  const streamUrl = videoUrl
    ? videoUrl.startsWith("/")
      ? videoUrl
      : `/api/v1/stream/${videoUrl}`
    : null;
  const filename = videoUrl ? videoUrl.split("/").pop() ?? "video.mp4" : null;

  return (
    <div className="flex flex-col gap-4">
      {/* Progress bar */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between text-xs">
          <span className="text-text-muted">{t("common.status." + task.status)}</span>
          <span className="font-medium text-text">{task.progress}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full bg-accent transition-all duration-500"
            style={{ width: `${task.progress}%` }}
          />
        </div>
      </div>

      {/* Stage checklist */}
      <div className="flex flex-col gap-1">
        {STAGES.map((stage) => {
          const isDone = currentStageOrder > stage.order;
          const isCurrent = currentStageOrder === stage.order && !isTerminal(task.status);
          const isPending = currentStageOrder < stage.order;
          return (
            <div key={stage.key} className="flex items-center gap-2 text-xs">
              {isDone && <IconCheck size={14} className="text-success" />}
              {isCurrent && <IconLoader2 size={14} className="animate-spin text-accent" />}
              {isPending && <IconCircle size={14} className="text-text-muted" />}
              <span
                className={
                  isDone
                    ? "text-text"
                    : isCurrent
                    ? "font-medium text-accent"
                    : "text-text-muted"
                }
              >
                {t(`create.stages.${stage.label}`)}
              </span>
            </div>
          );
        })}
      </div>

      {/* Logs */}
      {task.logs && task.logs.length > 0 && (
        <div
          ref={logsRef}
          className="max-h-40 overflow-y-auto rounded border border-border bg-background p-2 font-mono text-xs text-text-muted"
        >
          {task.logs.map((line, i) => (
            <div key={i} className="leading-5">
              {line}
            </div>
          ))}
        </div>
      )}

      {/* Completed state */}
      {task.status === "completed" && streamUrl && (
        <div className="flex flex-col gap-3">
          <video
            src={streamUrl}
            controls
            className="w-full rounded-lg border border-border"
          />
          <div className="flex items-center gap-2">
            <a
              href={`/api/v1/download/${filename}`}
              download={filename}
              className="inline-flex items-center gap-1.5 rounded border border-border px-3 py-1.5 text-xs font-medium text-text hover:border-accent hover:text-accent"
            >
              <IconDownload size={14} />
              {t("create.download")}
            </a>
            <Button
              variant="outline"
              size="sm"
              onClick={() => translateMutation.mutate()}
              disabled={translateMutation.isPending || translateMutation.isSuccess}
            >
              {translateMutation.isPending
                ? t("create.translating")
                : t("create.translateAll")}
            </Button>
          </div>
          {translateMutation.isSuccess && (
            <Badge variant="success">{t("common.status.completed")}</Badge>
          )}
          {translateMutation.isError && (
            <p className="text-xs text-danger">
              {(translateMutation.error as Error).message}
            </p>
          )}
        </div>
      )}

      {/* Failed state */}
      {task.status === "failed" && (
        <div className="flex flex-col gap-2 rounded border border-danger/40 bg-danger/10 p-3">
          <div className="flex items-center gap-2 text-sm text-danger">
            <IconAlertCircle size={16} />
            {task.error ?? t("common.error")}
          </div>
          <Button variant="outline" size="sm" onClick={onReset} className="w-fit">
            <IconRefresh size={14} />
            {t("create.retryGeneration")}
          </Button>
        </div>
      )}
    </div>
  );
}
