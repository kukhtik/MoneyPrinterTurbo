import * as React from "react";

interface Props {
  children: React.ReactNode;
  /** Optional extra reset hook (e.g. refetch) run when the user clicks retry. */
  onReset?: () => void;
}

interface State {
  error: Error | null;
}

/**
 * Catches render-time errors in the subtree so a single broken screen never
 * blanks the whole app. Shows a recoverable card with a retry button.
 * The boundary is intentionally dependency-free (no i18n/hooks) so it cannot
 * itself throw while rendering the fallback.
 */
export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    // eslint-disable-next-line no-console
    console.error("[ErrorBoundary] caught:", error, info.componentStack);
  }

  private reset = () => {
    this.setState({ error: null });
    this.props.onReset?.();
  };

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 p-8 text-center animate-[fadeIn_0.25s_ease]">
        <div className="text-4xl">⚠️</div>
        <div className="text-base font-semibold text-text">
          Экран дал сбой
        </div>
        <p className="max-w-md break-words text-xs text-text-muted">
          {error.message || "Unknown render error"}
        </p>
        <button
          type="button"
          onClick={this.reset}
          className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-accent/90"
        >
          Перезагрузить экран
        </button>
      </div>
    );
  }
}
