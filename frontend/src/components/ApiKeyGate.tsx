import * as React from "react";
import { useTranslation } from "react-i18next";
import { IconKey, IconX } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { setApiKey } from "@/lib/api";

interface ApiKeyGateProps {
  onSuccess: () => void;
  error?: boolean;
}

export function ApiKeyGate({ onSuccess, error }: ApiKeyGateProps) {
  const { t } = useTranslation();
  const [value, setValue] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!value.trim()) return;
    setSubmitting(true);
    setApiKey(value.trim());
    // Small delay to let parent re-render with key set
    setTimeout(() => {
      setSubmitting(false);
      onSuccess();
    }, 100);
  }

  return (
    /* Backdrop */
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="api-key-gate-title"
    >
      <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-2xl mx-4">
        {/* Header */}
        <div className="flex items-center gap-3 mb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent/20 text-accent">
            <IconKey size={20} />
          </div>
          <div>
            <h2 id="api-key-gate-title" className="text-base font-semibold text-text">
              {t("apiKey.title")}
            </h2>
            <p className="text-xs text-text-muted">{t("apiKey.description")}</p>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="mb-4 flex items-center gap-2 rounded border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            <IconX size={14} />
            {t("apiKey.invalid")}
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <Input
            placeholder={t("apiKey.placeholder")}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            type="password"
            autoFocus
            autoComplete="off"
            spellCheck={false}
          />
          <Button type="submit" disabled={!value.trim() || submitting}>
            {submitting ? t("common.loading") : t("apiKey.save")}
          </Button>
        </form>
      </div>
    </div>
  );
}
