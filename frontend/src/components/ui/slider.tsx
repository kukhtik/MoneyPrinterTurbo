import * as React from "react";
import { cn } from "@/lib/utils";

export interface SliderProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  showValue?: boolean;
}

const Slider = React.forwardRef<HTMLInputElement, SliderProps>(
  ({ className, label, showValue = true, id, value, ...props }, ref) => {
    const sliderId = id ?? label?.toLowerCase().replace(/\s+/g, "-");
    return (
      <div className={cn("flex flex-col gap-1 w-full", className)}>
        {(label || showValue) && (
          <div className="flex items-center justify-between">
            {label && (
              <label htmlFor={sliderId} className="text-xs font-medium text-text-muted">
                {label}
              </label>
            )}
            {showValue && value !== undefined && (
              <span className="text-xs text-text-muted tabular-nums">{value}</span>
            )}
          </div>
        )}
        <input
          ref={ref}
          type="range"
          id={sliderId}
          value={value}
          className={cn(
            "h-2 w-full cursor-pointer appearance-none rounded-full",
            "bg-border accent-accent",
            "disabled:cursor-not-allowed disabled:opacity-50",
          )}
          {...props}
        />
      </div>
    );
  },
);
Slider.displayName = "Slider";

export { Slider };
