import * as React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { ApiKeyGate } from "@/components/ApiKeyGate";
import { getApiKey, onUnauthorized } from "@/lib/api";

// Lazy-load pages to keep initial bundle small
const Create = React.lazy(() => import("@/pages/Create"));
const Library = React.lazy(() => import("@/pages/Library"));
const Settings = React.lazy(() => import("@/pages/Settings"));

export default function App() {
  // Show the gate when: no key stored, or server returned 401
  const [showGate, setShowGate] = React.useState<boolean>(!getApiKey());
  const [gateError, setGateError] = React.useState(false);

  // Subscribe to 401 signals from the API client
  React.useEffect(() => {
    const unsub = onUnauthorized(() => {
      setGateError(true);
      setShowGate(true);
    });
    return unsub;
  }, []);

  function handleKeySuccess() {
    setShowGate(false);
    setGateError(false);
  }

  return (
    <>
      {showGate && (
        <ApiKeyGate onSuccess={handleKeySuccess} error={gateError} />
      )}

      <React.Suspense
        fallback={
          <div className="flex h-screen items-center justify-center text-text-muted text-sm">
            Loading…
          </div>
        }
      >
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<Create />} />
            <Route path="library" element={<Library />} />
            <Route path="settings" element={<Settings />} />
            {/* Catch-all → home */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </React.Suspense>
    </>
  );
}
