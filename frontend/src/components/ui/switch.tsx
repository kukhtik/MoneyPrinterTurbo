import * as React from "react";
import { cn } from "@/lib/utils";

export interface SwitchProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "onChange"> {
  label?: string;
  onChange?: (checked: boolean) => void;
}

const Switch = React.forwardRef<HTMLInputElement, SwitchProps>(
  ({ className, label, id, checked, onChange, ...props }, ref) => {
    const switchId = id ?? label?.toLowerCase().replace(/\s+/g, "-");
    return (
      <label
        htmlFor={switchId}
        className={cn("flex items-center gap-2 cursor-pointer select-none", className)}
      >
        <span className="relative inline-flex h-5 w-9 shrink-0">
          <input
            ref={ref}
            type="checkbox"
            id={switchId}
            className="sr-only peer"
            checked={checked}
            onChange={(e) => onChange?.(e.target.checked)}
            {...props}
          />
          <span
            className={cn(
              "absolute inset-0 rounded-full transition-colors",
              "bg-border peer-checked:bg-accent",
              "peer-focus-visible:ring-2 peer-focus-visible:ring-accent peer-focus-visible:ring-offset-1",
            )}
          />
          <span
            className={cn(
              "absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform",
              "peer-checked:translate-x-4",
            )}
          />
        </span>
        {label && <span className="text-sm text-text">{label}</span>}
      </label>
    );
  },
);
Switch.displayName = "Switch";

export { Switch };
