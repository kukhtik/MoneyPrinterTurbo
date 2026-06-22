import * as React from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";

// TODO: Implement each settings panel:
//
// LLM         – provider dropdown, model select, API key input, temperature/max-tokens
//               API: llmApi.providers(), configApi.get/put()
//
// Озвучка     – TTS engine select, default voice, speed, pitch
//               API: voicesApi.list(), configApi.get/put()
//
// Сток        – Pexels/Pixabay API keys, preferred source, auto-download limit
//               API: configApi.get/put()
//
// Субтитры    – enable/disable, font, size, position, color, stroke
//               API: fontsApi.list(), configApi.get/put()
//
// Языки перевода – multi-select list of target languages for subtitle translation
//               API: configApi.get/put()
//
// Жанры       – manage custom genre tags applied to generated videos
//               API: configApi.get/put()
//
// Промпты     – edit system prompts by category
//               API: promptsApi.list(), promptsApi.get/put()
//
// Советчик    – advisor model config, topic seeds
//               API: advisorApi.advise(), configApi.get/put()
//
// Публикация  – YouTube OAuth connect/disconnect, default privacy/title template
//               API: youtubeApi.status(), youtubeApi.upload()
//
// Whisper     – model size, language, device (cpu/gpu)
//               API: configApi.get/put()
//
// Сеть        – proxy, request timeout, retry count
//               API: configApi.get/put()
//
// Задачи      – max concurrent tasks, cleanup policy, log retention
//               API: configApi.get/put()
//
// Приложение  – locale, theme, API key update, debug mode
//               API: configApi.get/put()

const CATEGORIES = [
  { key: "llm",         label: "LLM" },
  { key: "voice",       label: "Озвучка" },
  { key: "stock",       label: "Сток" },
  { key: "subtitles",   label: "Субтитры" },
  { key: "translation", label: "Языки перевода" },
  { key: "genres",      label: "Жанры" },
  { key: "prompts",     label: "Промпты" },
  { key: "advisor",     label: "Советчик" },
  { key: "publish",     label: "Публикация" },
  { key: "whisper",     label: "Whisper" },
  { key: "network",     label: "Сеть" },
  { key: "tasks",       label: "Задачи" },
  { key: "app",         label: "Приложение" },
] as const;

type CategoryKey = (typeof CATEGORIES)[number]["key"];

export default function Settings() {
  const { t } = useTranslation();
  const [active, setActive] = React.useState<CategoryKey>("llm");

  const activeCategory = CATEGORIES.find((c) => c.key === active);

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-xl font-bold text-text">{t("settings.title")}</h1>

      <div className="flex gap-6">
        {/* ── Category list ── */}
        <aside className="w-44 shrink-0">
          <nav className="flex flex-col gap-0.5" aria-label="Settings categories">
            {CATEGORIES.map(({ key, label }) => (
              <button
                key={key}
                onClick={() => setActive(key)}
                aria-current={active === key ? "page" : undefined}
                className={cn(
                  "flex items-center rounded px-3 py-2 text-sm font-medium text-left transition-colors",
                  active === key
                    ? "bg-accent/15 text-accent"
                    : "text-text-muted hover:text-text hover:bg-surface",
                )}
              >
                {label}
              </button>
            ))}
          </nav>
        </aside>

        {/* ── Panel ── */}
        <section
          className="flex-1 min-w-0 rounded-xl border border-border bg-surface p-6"
          aria-labelledby="settings-panel-title"
        >
          <h2
            id="settings-panel-title"
            className="text-base font-semibold text-text mb-4"
          >
            {activeCategory?.label}
          </h2>

          <div className="flex items-center justify-center py-20 text-text-muted text-sm border border-dashed border-border rounded-lg">
            {/* TODO: Render the panel for '{activeCategory?.key}' here */}
            Panel for <code className="mx-1 font-mono text-accent">{active}</code> — coming soon
          </div>
        </section>
      </div>
    </div>
  );
}
