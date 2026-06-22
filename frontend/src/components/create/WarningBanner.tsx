import { IconAlertCircle, IconAlertTriangle, IconInfoCircle } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface WarningItem {
  id: string;
  type: "error" | "warning" | "info";
  message: string;
  action?: { label: string; onClick: () => void };
}

interface WarningBannerProps {
  warnings: WarningItem[];
}

export function WarningBanner({ warnings }: WarningBannerProps) {
  if (warnings.length === 0) return null;

  return (
    <div className="flex flex-col gap-1">
      {warnings.map((w) => (
        <div
          key={w.id}
          className={cn(
            "flex items-center gap-2 rounded border px-3 py-2 text-xs",
            w.type === "error" && "border-danger/40 bg-danger/10 text-danger",
            w.type === "warning" && "border-warning/40 bg-warning/10 text-warning",
            w.type === "info" && "border-border bg-surface text-text-muted",
          )}
        >
          {w.type === "error" && <IconAlertCircle size={14} className="shrink-0" />}
          {w.type === "warning" && <IconAlertTriangle size={14} className="shrink-0" />}
          {w.type === "info" && <IconInfoCircle size={14} className="shrink-0" />}
          <span className="flex-1">{w.message}</span>
          {w.action && (
            <Button
              variant="ghost"
              size="xs"
              onClick={w.action.onClick}
              className="shrink-0"
            >
              {w.action.label}
            </Button>
          )}
        </div>
      ))}
    </div>
  );
}
