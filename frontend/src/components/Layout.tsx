import * as React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { ServerStatus } from "@/components/ServerStatus";
import {
  IconBolt,
  IconPlus,
  IconLibrary,
  IconSparkles,
  IconSettings,
  IconKey,
  IconSun,
  IconMoon,
  IconLanguage,
  IconPower,
} from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Tooltip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { getApiKey, systemApi } from "@/lib/api";

const LANGUAGES = [
  { code: "en", label: "EN" },
  { code: "ru", label: "RU" },
] as const;

type Lang = (typeof LANGUAGES)[number]["code"];

export function Layout() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();

  // Theme
  const [isDark, setIsDark] = React.useState<boolean>(() => {
    const saved = localStorage.getItem("storybeam_theme");
    return saved ? saved === "dark" : true;
  });

  React.useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark);
    document.documentElement.classList.toggle("light", !isDark);
    localStorage.setItem("storybeam_theme", isDark ? "dark" : "light");
  }, [isDark]);

  // Language
  const [lang, setLang] = React.useState<Lang>(
    () => (localStorage.getItem("storybeam_lang") as Lang) ?? "en",
  );

  function handleLangChange(code: Lang) {
    setLang(code);
    void i18n.changeLanguage(code);
    localStorage.setItem("storybeam_lang", code);
  }

  // API key indicator
  const hasKey = Boolean(getApiKey());

  // Shutdown state
  const [shutdownDone, setShutdownDone] = React.useState(false);

  async function handleShutdown() {
    if (!window.confirm(t("common.shutdownConfirm"))) return;
    try {
      await systemApi.shutdown();
    } catch {
      // Expected: server closes connection before responding fully
    }
    setShutdownDone(true);
  }

  const navItems = [
    { to: "/", label: t("nav.create"), icon: IconPlus, end: true },
    { to: "/prompts", label: t("nav.prompts"), icon: IconSparkles, end: false },
    { to: "/library", label: t("nav.library"), icon: IconLibrary, end: false },
    { to: "/settings", label: t("nav.settings"), icon: IconSettings, end: false },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-background">
      {/* ── Top nav ── */}
      <header className="sticky top-0 z-40 border-b border-border bg-surface/90 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-4">
          {/* Brand */}
          <button
            onClick={() => navigate("/")}
            className="flex items-center gap-2 text-accent font-bold text-lg tracking-tight shrink-0 hover:opacity-80 transition-opacity"
            aria-label="Go to home"
          >
            <IconBolt size={22} stroke={2.2} />
            <span>Storybeam</span>
          </button>

          {/* Nav tabs */}
          <nav
            className="flex items-center gap-1 ml-4"
            aria-label="Main navigation"
          >
            {navItems.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-accent/15 text-accent"
                      : "text-text-muted hover:text-text hover:bg-surface",
                  )
                }
              >
                <Icon size={16} />
                {label}
              </NavLink>
            ))}
          </nav>

          {/* Spacer */}
          <div className="flex-1" />

          {/* Right controls */}
          <div className="flex items-center gap-2">
            {/* Language switcher */}
            <div
              className="flex items-center gap-0.5 rounded border border-border bg-background p-0.5"
              role="group"
              aria-label="Language"
            >
              <IconLanguage size={14} className="text-text-muted ml-1 mr-0.5" />
              {LANGUAGES.map(({ code, label }) => (
                <button
                  key={code}
                  onClick={() => handleLangChange(code)}
                  aria-pressed={lang === code}
                  className={cn(
                    "rounded px-2 py-0.5 text-xs font-medium transition-colors",
                    lang === code
                      ? "bg-accent text-white"
                      : "text-text-muted hover:text-text",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* Theme toggle */}
            <Tooltip content={isDark ? t("theme.light") : t("theme.dark")}>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => setIsDark((d) => !d)}
                aria-label="Toggle theme"
              >
                {isDark ? <IconSun size={16} /> : <IconMoon size={16} />}
              </Button>
            </Tooltip>

            <ServerStatus />

            {/* API key indicator */}
            <Tooltip content="API Key" side="bottom">
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => navigate("/settings")}
                aria-label="API key status"
              >
                <IconKey
                  size={16}
                  className={hasKey ? "text-success" : "text-danger"}
                />
              </Button>
            </Tooltip>

            {/* Power / shutdown button */}
            <Tooltip content={t("common.shutdown")} side="bottom">
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={handleShutdown}
                aria-label={t("common.shutdown")}
                className="text-text-muted hover:text-danger"
              >
                <IconPower size={16} />
              </Button>
            </Tooltip>
          </div>
        </div>
      </header>

      {/* ── Page content ── */}
      <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-6">
        <Outlet />
      </main>

      {/* ── Footer ── */}
      <footer className="border-t border-border py-3 text-center text-xs text-text-muted">
        Storybeam &mdash; AI Video Generator
      </footer>

      {/* ── Shutdown overlay ── */}
      {shutdownDone && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-background/95 backdrop-blur"
          role="status"
          aria-live="assertive"
        >
          <div className="text-center space-y-4 px-8">
            <IconPower size={48} className="mx-auto text-danger" />
            <p className="text-xl font-semibold text-text">
              {t("common.shutdownDone")}
            </p>
            <p className="text-sm text-text-muted">
              {t("common.shutdownClose")}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
