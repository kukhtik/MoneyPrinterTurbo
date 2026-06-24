import { useQuery } from "@tanstack/react-query";
import { systemApi, type SystemStatus } from "@/lib/api";

const Row = ({ label, ok }: { label: string; ok: boolean }) => (
  <div className="flex items-center justify-between gap-3 py-0.5">
    <span className="text-text-muted">{label}</span>
    <span className={ok ? "text-success" : "text-danger"}>{ok ? "✓" : "✕"}</span>
  </div>
);

/**
 * Compact server/API status indicator for the top bar. Polls /system/status and
 * shows a coloured dot; hover reveals API, LLM-egress (tunnel) and provider state.
 */
export function ServerStatus() {
  const { data, isError } = useQuery({
    queryKey: ["systemStatus"],
    queryFn: () => systemApi.status(),
    refetchInterval: 12000,
    retry: false,
    staleTime: 8000,
  });

  const st: SystemStatus | undefined = data?.data;
  // red = API unreachable; amber = API up but egress down; green = all good
  const color = isError ? "bg-danger" : st?.tunnel ? "bg-success" : "bg-warning";
  const label = isError
    ? "API недоступен"
    : st?.tunnel
      ? "Всё работает"
      : "Генерация недоступна (туннель)";
  const providers = st?.providers ?? {};

  return (
    <div className="group relative">
      <button
        type="button"
        aria-label="Статус серверов"
        className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-text-muted transition-colors hover:bg-surface"
      >
        <span className={`inline-block h-2 w-2 rounded-full ${color} ${isError || !st?.tunnel ? "" : "animate-pulse"}`} />
        <span className="hidden sm:inline">Серверы</span>
      </button>

      {/* Hover panel */}
      <div className="invisible absolute right-0 top-full z-50 mt-2 w-64 rounded-lg border border-border bg-surface p-3 text-xs opacity-0 shadow-lg transition-all group-hover:visible group-hover:opacity-100">
        <div className="mb-2 flex items-center gap-2 font-semibold text-text">
          <span className={`inline-block h-2 w-2 rounded-full ${color}`} />
          {label}
        </div>

        <Row label="API-сервер" ok={!isError} />
        <Row label="LLM-туннель (Google/11Labs)" ok={Boolean(st?.tunnel)} />
        {st && !st.tunnel && (
          <div className="mb-1 mt-0.5 rounded bg-warning/10 p-1.5 text-[11px] text-warning">
            Текст/картинки/Veo/голос недоступны из СНГ без туннеля. Подними VM + туннель
            или переключись на резервный стек (Pollinations/OpenRouter/edge-tts).
          </div>
        )}

        <div className="my-2 border-t border-border" />
        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-text-muted">
          Провайдеры (ключ задан)
        </div>
        <Row label="Gemini" ok={Boolean(providers.gemini)} />
        <Row label="ElevenLabs" ok={Boolean(providers.elevenlabs)} />
        <Row label="OpenRouter" ok={Boolean(providers.openrouter)} />
        <Row label="MiniMax" ok={Boolean(providers.minimax)} />
        <Row label="Kling" ok={Boolean(providers.kling)} />
        <Row label="Pollinations (free)" ok={Boolean(providers.pollinations)} />

        {st && (
          <>
            <div className="my-2 border-t border-border" />
            <div className="flex flex-col gap-0.5 text-[11px] text-text-muted">
              <div className="truncate">🖼 {st.image_model || "—"}</div>
              <div className="truncate">🎬 {st.veo_model || "—"}</div>
              <div>📡 source: {st.video_source || "—"}</div>
              <div>
                🤖 Telegram-бот:{" "}
                <span className={st.telegram_running ? "text-success" : "text-text-muted"}>
                  {st.telegram_running
                    ? "работает"
                    : st.telegram_enabled
                      ? "вкл (не запущен)"
                      : "выкл"}
                </span>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
