import * as React from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { ApiKeyGate } from "@/components/ApiKeyGate";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { getApiKey, onUnauthorized } from "@/lib/api";

// Lazy-load pages to keep initial bundle small
const Create = React.lazy(() => import("@/pages/Create"));
const Library = React.lazy(() => import("@/pages/Library"));
const Settings = React.lazy(() => import("@/pages/Settings"));
const Prompts = React.lazy(() => import("@/pages/Prompts"));

const PageLoading = () => (
  <div className="flex h-[60vh] items-center justify-center text-sm text-text-muted">
    Loading…
  </div>
);

// Isolates each page: a render error or a lazy-load failure only affects the
// page area (the nav/shell stay alive) and resets automatically on navigation.
function PageFrame({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  return (
    <ErrorBoundary key={location.pathname}>
      <React.Suspense fallback={<PageLoading />}>
        <div className="page-enter">{children}</div>
      </React.Suspense>
    </ErrorBoundary>
  );
}

export default function App() {
  // Show the gate when: no key stored, or server returned 401
  const [showGate, setShowGate] = React.useState<boolean>(!getApiKey());
  const [gateError, setGateError] = React.useState(false);

  // Subscribe to 401 signals from the API client
  React.useEffect(() => {
    const unsub = onUnauthorized(() => {
      // A missing key is not an error: the gate is already open. Only show
      // the red banner after a previously stored key was rejected.
      setGateError(Boolean(getApiKey()));
      setShowGate(true);
    });
    return unsub;
  }, []);

  function handleKeySuccess() {
    setShowGate(false);
    setGateError(false);
    // Reload so every already-mounted query retries with the new key.
    window.location.reload();
  }

  return (
    <>
      {showGate && (
        <ApiKeyGate onSuccess={handleKeySuccess} error={gateError} />
      )}

      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<PageFrame><Create /></PageFrame>} />
          <Route path="prompts" element={<PageFrame><Prompts /></PageFrame>} />
          <Route path="library" element={<PageFrame><Library /></PageFrame>} />
          <Route path="settings" element={<PageFrame><Settings /></PageFrame>} />
          {/* Catch-all → home */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </>
  );
}
