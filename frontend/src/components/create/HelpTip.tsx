import { IconInfoCircle } from "@tabler/icons-react";
import { Tooltip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

interface HelpTipProps {
  content: string;
  className?: string;
}

export function HelpTip({ content, className }: HelpTipProps) {
  return (
    <Tooltip content={content} side="top">
      <span className={cn("inline-flex cursor-help text-text-muted hover:text-accent", className)}>
        <IconInfoCircle size={14} />
      </span>
    </Tooltip>
  );
}
