import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  IconVideo,
  IconRefresh,
  IconChevronLeft,
  IconChevronRight,
  IconLoader2,
  IconPlus,
} from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { tasksApi, type BackendTask } from "@/lib/api";
import { TaskCard } from "@/components/library/TaskCard";
import { cn } from "@/lib/utils";

// ─── Constants ────────────────────────────────────────────────────────────────

const PAGE_SIZE = 20;

// ─── Helpers ──────────────────────────────────────────────────────────────────

function isActiveTask(task: BackendTask): boolean {
  const s = task.state as string | undefined;
  if (!s) return false;
  return s === "4" || s === "processing" || s === "running" || s === "pending";
}

// ─── Skeleton card ────────────────────────────────────────────────────────────

function SkeletonCard() {
  return (
    <div className="h-24 rounded-lg bg-surface animate-pulse border border-border" />
  );
}

// ─── Library page ─────────────────────────────────────────────────────────────

export default function Library() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["tasks", page],
    queryFn: () => tasksApi.list(page, PAGE_SIZE),
    refetchInterval: (query) => {
      const tasks: BackendTask[] = query.state.data?.data?.tasks ?? [];
      return tasks.some(isActiveTask) ? 3000 : false;
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => tasksApi.delete(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
  });

  // Unwrap envelope
  const envelope = data?.data;
  const tasks: BackendTask[] = envelope?.tasks ?? [];
  const total: number = envelope?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const canPrev = page > 1;
  const canNext = page * PAGE_SIZE < total;

  function handlePrev() {
    if (canPrev) setPage((p) => p - 1);
  }

  function handleNext() {
    if (canNext) setPage((p) => p + 1);
  }

  return (
    <div className="flex flex-col gap-6">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-text">{t("library.title")}</h1>
          {total > 0 && (
            <Badge variant="neutral" className="text-xs">
              {t("library.totalTasks", { count: total })}
            </Badge>
          )}
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void refetch()}
          aria-label={t("common.retry")}
          className="flex items-center gap-1.5"
        >
          <IconRefresh size={14} />
          <span className="hidden sm:inline">{t("common.retry")}</span>
        </Button>
      </div>

      {/* Loading skeletons */}
      {isLoading && (
        <div className="flex flex-col gap-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      )}

      {/* Error state */}
      {isError && (
        <div className="flex flex-col items-center gap-4 py-16 text-center">
          <span className="text-sm text-danger">{t("common.error")}</span>
          <Button variant="outline" size="sm" onClick={() => void refetch()}>
            <IconRefresh size={14} className="mr-1.5" />
            {t("common.retry")}
          </Button>
        </div>
      )}

      {/* Empty state */}
      {!isLoading && !isError && tasks.length === 0 && (
        <div
          className={cn(
            "flex flex-col items-center justify-center gap-4 rounded-xl",
            "border border-dashed border-border py-20 text-text-muted"
          )}
        >
          <IconVideo size={40} aria-hidden="true" />
          <p className="text-sm text-center max-w-xs">{t("library.empty")}</p>
          <Link
            to="/"
            className="inline-flex h-8 items-center gap-1.5 rounded bg-accent px-3 text-sm font-medium text-white hover:opacity-90 transition-opacity"
          >
            <IconPlus size={14} />
            {t("nav.create")}
          </Link>
        </div>
      )}

      {/* Task list */}
      {!isLoading && !isError && tasks.length > 0 && (
        <>
          <div className="flex flex-col gap-3">
            {tasks.map((task, i) => (
              <TaskCard
                key={(task.task_id as string | undefined) ?? `task-${i}`}
                task={task}
                onDelete={(id) => deleteMutation.mutate(id)}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handlePrev}
                disabled={!canPrev}
                aria-label={t("common.back")}
              >
                <IconChevronLeft size={14} />
              </Button>

              <span className="text-sm text-text-muted">
                {t("library.page")} {page} {t("library.of")} {totalPages}
              </span>

              <Button
                variant="outline"
                size="sm"
                onClick={handleNext}
                disabled={!canNext}
                aria-label={t("common.next")}
              >
                <IconChevronRight size={14} />
              </Button>
            </div>
          )}

          {/* Loading indicator for mutations */}
          {deleteMutation.isPending && (
            <div className="flex items-center justify-center gap-2 text-xs text-text-muted py-1">
              <IconLoader2 size={12} className="animate-spin" />
              {t("common.loading")}
            </div>
          )}
        </>
      )}
    </div>
  );
}
