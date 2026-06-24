import * as React from "react";
import { cn } from "@/lib/utils";

interface TabsContextValue {
  active: string;
  setActive: (id: string) => void;
}

const TabsContext = React.createContext<TabsContextValue | null>(null);

function useTabsContext(): TabsContextValue {
  const ctx = React.useContext(TabsContext);
  if (!ctx) throw new Error("Tabs sub-components must be inside <Tabs>");
  return ctx;
}

interface TabsProps extends React.HTMLAttributes<HTMLDivElement> {
  defaultValue: string;
  value?: string;
  onValueChange?: (value: string) => void;
}

const Tabs = React.forwardRef<HTMLDivElement, TabsProps>(
  ({ defaultValue, value, onValueChange, children, className, ...props }, ref) => {
    const [internalActive, setInternalActive] = React.useState(defaultValue);
    const active = value ?? internalActive;

    const setActive = React.useCallback(
      (id: string) => {
        setInternalActive(id);
        onValueChange?.(id);
      },
      [onValueChange],
    );

    return (
      <TabsContext.Provider value={{ active, setActive }}>
        <div ref={ref} className={cn("flex flex-col", className)} {...props}>
          {children}
        </div>
      </TabsContext.Provider>
    );
  },
);
Tabs.displayName = "Tabs";

const TabsList = React.forwardRef<HTMLDivElement, React.HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div
      ref={ref}
      role="tablist"
      className={cn(
        "flex items-center gap-1 border-b border-border",
        className,
      )}
      {...props}
    />
  ),
);
TabsList.displayName = "TabsList";

interface TabsTriggerProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  value: string;
}

const TabsTrigger = React.forwardRef<HTMLButtonElement, TabsTriggerProps>(
  ({ value, className, children, ...props }, ref) => {
    const { active, setActive } = useTabsContext();
    const isActive = active === value;
    return (
      <button
        ref={ref}
        role="tab"
        aria-selected={isActive}
        onClick={() => setActive(value)}
        className={cn(
          "px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px",
          isActive
            ? "border-accent text-text"
            : "border-transparent text-text-muted hover:text-text",
          className,
        )}
        {...props}
      >
        {children}
      </button>
    );
  },
);
TabsTrigger.displayName = "TabsTrigger";

interface TabsContentProps extends React.HTMLAttributes<HTMLDivElement> {
  value: string;
}

const TabsContent = React.forwardRef<HTMLDivElement, TabsContentProps>(
  ({ value, className, ...props }, ref) => {
    const { active } = useTabsContext();
    const isActive = active === value;
    // Keep-alive: stay mounted but hidden when inactive so switching tabs never
    // unmounts/remounts the panel (no state loss, no layout flash on fast switch).
    return (
      <div
        ref={ref}
        role="tabpanel"
        hidden={!isActive}
        className={cn("pt-4", !isActive && "hidden", className)}
        {...props}
      />
    );
  },
);
TabsContent.displayName = "TabsContent";

export { Tabs, TabsList, TabsTrigger, TabsContent };
