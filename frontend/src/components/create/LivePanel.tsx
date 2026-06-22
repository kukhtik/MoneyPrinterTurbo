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
import {
  tasksApi,
  translateApi,
  buildStreamUrl,
  buildDownloadUrl,
  type BackendTask,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

// Backend lifecycle states (task.state field)
const TERMINAL_STATES = ["completed", "failed", "cancelled"];

function isTerminal(state: string | undefined): boolean {
  return state !== undefined && TERMINAL_STATES.includes(state);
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

function getStageOrder(state: string | undefined, progress: number): number {
  if (state === "completed") return 5;
  if (state === "failed" || state === "cancelled") return -1;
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

  // translateJobId tracks the job started by POST /tasks/{id}/translate
  const [translateJobId, setTranslateJobId] = React.useState<string | null>(null);

  // Fetch task state — backend returns {status, message, data: BackendTask}
  const { data: taskEnvelope } = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => tasksApi.get(taskId!),
    enabled: taskId !== null,
    refetchInterval: (query) => {
      const task = query.state.data?.data;
      return isTerminal(task?.state) ? false : 2000;
    },
  });

  const task: BackendTask | undefined = taskEnvelope?.data;

  // Start a translate job: POST /tasks/{id}/translate → {job_id}
  const translateStartMutation = useMutation({
    mutationFn: () =>
      translateApi.start(taskId!, {}),
    onSuccess: (res) => {
      setTranslateJobId(res.data.job_id);
    },
  });

  // Poll translate job status: GET /translate/{job_id}
  const { data: translateJobEnvelope } = useQuery({
    queryKey: ["translate-job", translateJobId],
    queryFn: () => translateApi.getStatus(translateJobId!),
    enabled: translateJobId !== null,
    refetchInterval: (query) => {
      const job = query.state.data?.data;
      if (!job) return 3000;
      return job.status === "completed" || job.status === "failed" ? false : 3000;
    },
  });

  const translateJob = translateJobEnvelope?.data;

  // Auto-scroll logs
  React.useEffect(() => {
    if (logsRef.current) {
      logsRef.current.scrollTop = logsRef.current.scrollHeight;
    }
  }, [task?.log_lines]);

  // Reset translate state when task changes
  React.useEffect(() => {
    setTranslateJobId(null);
  }, [taskId]);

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

  const state = task.state ?? "pending";
  const progress = task.progress ?? 0;
  const logLines: string[] = Array.isArray(task.log_lines) ? task.log_lines : [];
  const currentStageOrder = getStageOrder(state, progress);

  // Build video URL from task.videos[0] (relative task path)
  const videoPath = task.videos && task.videos.length > 0 ? task.videos[0] : null;
  const streamUrl = videoPath ? buildStreamUrl(videoPath) : null;
  const downloadUrl = videoPath ? buildDownloadUrl(videoPath) : null;
  const filename = videoPath ? videoPath.split("/").pop() ?? "video.mp4" : "video.mp4";

  const translateIsRunning =
    translateStartMutation.isPending ||
    (translateJob && translateJob.status !== "completed" && translateJob.status !== "failed");
  const translateDone = translateJob?.status === "completed";
  const translateFailed =
    translateStartMutation.isError || translateJob?.status === "failed";

  return (
    <div className="flex flex-col gap-4">
      {/* Progress bar */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between text-xs">
          <span className="text-text-muted">{t("common.status." + state)}</span>
          <span className="font-medium text-text">{progress}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full bg-accent transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* Stage checklist */}
      <div className="flex flex-col gap-1">
        {STAGES.map((stage) => {
          const isDone = currentStageOrder > stage.order;
          const isCurrent = currentStageOrder === stage.order && !isTerminal(state);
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
      {logLines.length > 0 && (
        <div
          ref={logsRef}
          className="max-h-40 overflow-y-auto rounded border border-border bg-background p-2 font-mono text-xs text-text-muted"
        >
          {logLines.map((line, i) => (
            <div key={i} className="leading-5">
              {line}
            </div>
          ))}
        </div>
      )}

      {/* Completed state */}
      {state === "completed" && streamUrl && (
        <div className="flex flex-col gap-3">
          <video
            src={streamUrl}
            controls
            className="w-full rounded-lg border border-border"
          />
          <div className="flex items-center gap-2">
            <a
              href={downloadUrl ?? "#"}
              download={filename}
              className="inline-flex items-center gap-1.5 rounded border border-border px-3 py-1.5 text-xs font-medium text-text hover:border-accent hover:text-accent"
            >
              <IconDownload size={14} />
              {t("create.download")}
            </a>
            <Button
              variant="outline"
              size="sm"
              onClick={() => translateStartMutation.mutate()}
              disabled={!!translateIsRunning || translateDone}
            >
              {translateIsRunning ? (
                <>
                  <IconLoader2 size={14} className="animate-spin" />
                  {t("create.translating")}
                  {translateJob?.progress != null && ` ${translateJob.progress}%`}
                </>
              ) : (
                t("create.translateAll")
              )}
            </Button>
          </div>
          {translateDone && (
            <Badge variant="success">{t("common.status.completed")}</Badge>
          )}
          {translateFailed && (
            <p className="text-xs text-danger">
              {translateJob?.error ??
                (translateStartMutation.error as Error | null)?.message ??
                t("common.error")}
            </p>
          )}
        </div>
      )}

      {/* Failed state */}
      {state === "failed" && (
        <div className="flex flex-col gap-2 rounded border border-danger/40 bg-danger/10 p-3">
          <div className="flex items-center gap-2 text-sm text-danger">
            <IconAlertCircle size={16} />
            {(task.error as string | undefined) ?? t("common.error")}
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
