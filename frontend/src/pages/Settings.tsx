import * as React from "react";
import { useTranslation } from "react-i18next";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import {
  configApi,
  promptsApi,
  genresApi,
  ollamaApi,
  voicesApi,
  fontsApi,
  llmApi,
  type PromptEntry,
  type PromptStepPatch,
  type Genre,
  type GenreCreateRequest,
  type GenreUpdateRequest,
  type OllamaModelItem,
  type VoiceItem,
  type LlmProvider,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import {
  IconPlus,
  IconTrash,
  IconCheck,
  IconRefresh,
  IconX,
  IconKey,
  IconChevronDown,
  IconChevronUp,
  IconAlertCircle,
  IconEdit,
} from "@tabler/icons-react";

// ─── Shared utilities ─────────────────────────────────────────────────────────

function SaveFeedback({ message }: { message: string }) {
  if (!message) return null;
  return (
    <span className="inline-flex items-center gap-1 text-sm text-green-600 dark:text-green-400">
      <IconCheck size={14} />
      {message}
    </span>
  );
}

interface SecretFieldProps {
  label: string;
  isSet: boolean;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}

function SecretField({ label, isSet, value, onChange, placeholder }: SecretFieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium text-text">{label}</span>
        <Badge variant={isSet ? "success" : "neutral"}>
          {isSet ? "задан" : "не задан"}
        </Badge>
      </div>
      <Input
        type="password"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder ?? "Введите новый ключ…"}
      />
    </div>
  );
}

function LoadingState() {
  return (
    <div className="py-10 text-center text-text-muted text-sm">Загрузка…</div>
  );
}

function ErrorState({ message }: { message: string }) {
  return (
    <div className="flex items-center gap-2 py-6 text-sm text-red-500">
      <IconAlertCircle size={16} />
      <span>{message}</span>
    </div>
  );
}

function useSaveFeedback() {
  const [msg, setMsg] = React.useState("");
  const show = React.useCallback((text = "Сохранено!") => {
    setMsg(text);
    setTimeout(() => setMsg(""), 2000);
  }, []);
  return { msg, show };
}

// ─── LLM Panel ────────────────────────────────────────────────────────────────

function LlmPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const { data: providers } = useQuery({
    queryKey: ["llm-providers"],
    queryFn: () => llmApi.providers().then((r) => r.data.providers),
  });

  const { data: ollamaModels } = useQuery({
    queryKey: ["ollama-models"],
    queryFn: () => ollamaApi.models().then((r) => r.data.models),
  });

  const [draft, setDraft] = React.useState<Record<string, string>>({});
  const [enableG4f, setEnableG4f] = React.useState(false);

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setEnableG4f(Boolean(app["enable_g4f"]));
    setDraft({
      llm_provider: String(app["llm_provider"] ?? ""),
      openai_base_url: String(app["openai_base_url"] ?? ""),
      openai_model_name: String(app["openai_model_name"] ?? ""),
      aihubmix_base_url: String(app["aihubmix_base_url"] ?? ""),
      aihubmix_model_name: String(app["aihubmix_model_name"] ?? ""),
      moonshot_model_name: String(app["moonshot_model_name"] ?? ""),
      azure_base_url: String(app["azure_base_url"] ?? ""),
      azure_model_name: String(app["azure_model_name"] ?? ""),
      azure_api_version: String(app["azure_api_version"] ?? ""),
      qwen_model_name: String(app["qwen_model_name"] ?? ""),
      deepseek_base_url: String(app["deepseek_base_url"] ?? ""),
      deepseek_model_name: String(app["deepseek_model_name"] ?? ""),
      gemini_model_name: String(app["gemini_model_name"] ?? ""),
      grok_base_url: String(app["grok_base_url"] ?? ""),
      grok_model_name: String(app["grok_model_name"] ?? ""),
      ollama_base_url: String(app["ollama_base_url"] ?? ""),
      ollama_model_name: String(app["ollama_model_name"] ?? ""),
      ollama_cloud_base_url: String(app["ollama_cloud_base_url"] ?? ""),
      ollama_cloud_model_name: String(app["ollama_cloud_model_name"] ?? ""),
      minimax_base_url: String(app["minimax_base_url"] ?? ""),
      minimax_model_name: String(app["minimax_model_name"] ?? ""),
      mimo_base_url: String(app["mimo_base_url"] ?? ""),
      mimo_model_name: String(app["mimo_model_name"] ?? ""),
      litellm_base_url: String(app["litellm_base_url"] ?? ""),
      litellm_model_name: String(app["litellm_model_name"] ?? ""),
      cloudflare_account_id: String(app["cloudflare_account_id"] ?? ""),
      cloudflare_model_name: String(app["cloudflare_model_name"] ?? ""),
      g4f_model_name: String(app["g4f_model_name"] ?? ""),
      oneapi_base_url: String(app["oneapi_base_url"] ?? ""),
      oneapi_model_name: String(app["oneapi_model_name"] ?? ""),
      ernie_base_url: String(app["ernie_base_url"] ?? ""),
      ernie_model_name: String(app["ernie_model_name"] ?? ""),
      modelscope_base_url: String(app["modelscope_base_url"] ?? ""),
      modelscope_model_name: String(app["modelscope_model_name"] ?? ""),
      pollinations_base_url: String(app["pollinations_base_url"] ?? ""),
      pollinations_model_name: String(app["pollinations_model_name"] ?? ""),
      // secret drafts (empty means unchanged)
      openai_api_key: "",
      aihubmix_api_key: "",
      moonshot_api_key: "",
      azure_api_key: "",
      qwen_api_key: "",
      deepseek_api_key: "",
      gemini_api_key: "",
      grok_api_key: "",
      ollama_cloud_api_key: "",
      minimax_api_key: "",
      mimo_api_key: "",
      litellm_api_key: "",
      cloudflare_api_key: "",
      siliconflow_api_key: "",
      oneapi_api_key: "",
      ernie_api_key: "",
      ernie_secret_key: "",
      modelscope_api_key: "",
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["config"] });
      show();
    },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const app = (cfg?.app as Record<string, unknown>) ?? {};
  const provider = draft.llm_provider || String(app["llm_provider"] ?? "openai");

  const providerOptions = (Array.isArray(providers) ? providers : []).map((p: LlmProvider) => ({
    value: p.id,
    label: p.display_name,
  }));

  const ollamaModelOptions = (Array.isArray(ollamaModels) ? ollamaModels : []).map((m: OllamaModelItem) => ({
    value: m.id,
    label: m.name,
  }));

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));
  const isSet = (key: string) => Boolean(app[`${key}_set`]);

  const handleSave = () => {
    const updates: Record<string, unknown> = {};
    if (draft.llm_provider) updates.llm_provider = draft.llm_provider;
    updates.enable_g4f = enableG4f;

    const secretKeys = [
      "openai_api_key", "aihubmix_api_key", "moonshot_api_key", "azure_api_key",
      "qwen_api_key", "deepseek_api_key", "gemini_api_key", "grok_api_key",
      "ollama_cloud_api_key", "minimax_api_key", "mimo_api_key", "litellm_api_key",
      "cloudflare_api_key", "siliconflow_api_key", "oneapi_api_key",
      "ernie_api_key", "ernie_secret_key", "modelscope_api_key",
    ];
    secretKeys.forEach((k) => { if (draft[k]) updates[k] = draft[k]; });

    const textKeys = [
      "openai_base_url", "openai_model_name", "aihubmix_base_url", "aihubmix_model_name",
      "moonshot_model_name", "azure_base_url", "azure_model_name", "azure_api_version",
      "qwen_model_name", "deepseek_base_url", "deepseek_model_name", "gemini_model_name",
      "grok_base_url", "grok_model_name", "ollama_base_url", "ollama_model_name",
      "ollama_cloud_base_url", "ollama_cloud_model_name", "minimax_base_url",
      "minimax_model_name", "mimo_base_url", "mimo_model_name", "litellm_base_url",
      "litellm_model_name", "cloudflare_account_id", "cloudflare_model_name",
      "g4f_model_name", "oneapi_base_url", "oneapi_model_name", "ernie_base_url",
      "ernie_model_name", "modelscope_base_url", "modelscope_model_name",
      "pollinations_base_url", "pollinations_model_name",
    ];
    textKeys.forEach((k) => { if (draft[k] !== undefined) updates[k] = draft[k]; });

    mutation.mutate(updates);
  };

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("settings.llm.title", "LLM Провайдер")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <Select
            label={t("settings.llm.provider", "Провайдер")}
            value={provider}
            onChange={(e) => set("llm_provider", e.target.value)}
            options={providerOptions.length ? providerOptions : [{ value: provider, label: provider }]}
          />

          {provider === "openai" && (
            <>
              <SecretField label="OpenAI API Key" isSet={isSet("openai_api_key")} value={draft.openai_api_key ?? ""} onChange={(v) => set("openai_api_key", v)} />
              <Input label="Base URL" value={draft.openai_base_url} onChange={(e) => set("openai_base_url", e.target.value)} placeholder="https://api.openai.com/v1" />
              <Input label="Model" value={draft.openai_model_name} onChange={(e) => set("openai_model_name", e.target.value)} placeholder="gpt-4o" />
            </>
          )}
          {provider === "aihubmix" && (
            <>
              <SecretField label="AIHubMix API Key" isSet={isSet("aihubmix_api_key")} value={draft.aihubmix_api_key ?? ""} onChange={(v) => set("aihubmix_api_key", v)} />
              <Input label="Base URL" value={draft.aihubmix_base_url} onChange={(e) => set("aihubmix_base_url", e.target.value)} />
              <Input label="Model" value={draft.aihubmix_model_name} onChange={(e) => set("aihubmix_model_name", e.target.value)} />
            </>
          )}
          {provider === "moonshot" && (
            <>
              <SecretField label="Moonshot API Key" isSet={isSet("moonshot_api_key")} value={draft.moonshot_api_key ?? ""} onChange={(v) => set("moonshot_api_key", v)} />
              <Input label="Model" value={draft.moonshot_model_name} onChange={(e) => set("moonshot_model_name", e.target.value)} />
            </>
          )}
          {provider === "azure" && (
            <>
              <SecretField label="Azure API Key" isSet={isSet("azure_api_key")} value={draft.azure_api_key ?? ""} onChange={(v) => set("azure_api_key", v)} />
              <Input label="Base URL" value={draft.azure_base_url} onChange={(e) => set("azure_base_url", e.target.value)} />
              <Input label="Model" value={draft.azure_model_name} onChange={(e) => set("azure_model_name", e.target.value)} />
              <Input label="API Version" value={draft.azure_api_version} onChange={(e) => set("azure_api_version", e.target.value)} />
            </>
          )}
          {provider === "qwen" && (
            <>
              <SecretField label="Qwen API Key" isSet={isSet("qwen_api_key")} value={draft.qwen_api_key ?? ""} onChange={(v) => set("qwen_api_key", v)} />
              <Input label="Model" value={draft.qwen_model_name} onChange={(e) => set("qwen_model_name", e.target.value)} />
            </>
          )}
          {provider === "deepseek" && (
            <>
              <SecretField label="DeepSeek API Key" isSet={isSet("deepseek_api_key")} value={draft.deepseek_api_key ?? ""} onChange={(v) => set("deepseek_api_key", v)} />
              <Input label="Base URL" value={draft.deepseek_base_url} onChange={(e) => set("deepseek_base_url", e.target.value)} />
              <Input label="Model" value={draft.deepseek_model_name} onChange={(e) => set("deepseek_model_name", e.target.value)} />
            </>
          )}
          {provider === "gemini" && (
            <>
              <SecretField label="Gemini API Key" isSet={isSet("gemini_api_key")} value={draft.gemini_api_key ?? ""} onChange={(v) => set("gemini_api_key", v)} />
              <Input label="Model" value={draft.gemini_model_name} onChange={(e) => set("gemini_model_name", e.target.value)} />
            </>
          )}
          {provider === "grok" && (
            <>
              <SecretField label="Grok API Key" isSet={isSet("grok_api_key")} value={draft.grok_api_key ?? ""} onChange={(v) => set("grok_api_key", v)} />
              <Input label="Base URL" value={draft.grok_base_url} onChange={(e) => set("grok_base_url", e.target.value)} />
              <Input label="Model" value={draft.grok_model_name} onChange={(e) => set("grok_model_name", e.target.value)} />
            </>
          )}
          {provider === "ollama" && (
            <>
              <Input label="Ollama Base URL" value={draft.ollama_base_url} onChange={(e) => set("ollama_base_url", e.target.value)} placeholder="http://localhost:11434" />
              {ollamaModelOptions.length > 0 ? (
                <Select label="Model" value={draft.ollama_model_name} onChange={(e) => set("ollama_model_name", e.target.value)} options={ollamaModelOptions} />
              ) : (
                <Input label="Model Name" value={draft.ollama_model_name} onChange={(e) => set("ollama_model_name", e.target.value)} />
              )}
            </>
          )}
          {provider === "ollama-cloud" && (
            <>
              <SecretField label="Ollama Cloud API Key" isSet={isSet("ollama_cloud_api_key")} value={draft.ollama_cloud_api_key ?? ""} onChange={(v) => set("ollama_cloud_api_key", v)} />
              <Input label="Base URL" value={draft.ollama_cloud_base_url} onChange={(e) => set("ollama_cloud_base_url", e.target.value)} />
              <Input label="Model" value={draft.ollama_cloud_model_name} onChange={(e) => set("ollama_cloud_model_name", e.target.value)} />
            </>
          )}
          {provider === "minimax" && (
            <>
              <SecretField label="MiniMax API Key" isSet={isSet("minimax_api_key")} value={draft.minimax_api_key ?? ""} onChange={(v) => set("minimax_api_key", v)} />
              <Input label="Base URL" value={draft.minimax_base_url} onChange={(e) => set("minimax_base_url", e.target.value)} />
              <Input label="Model" value={draft.minimax_model_name} onChange={(e) => set("minimax_model_name", e.target.value)} />
            </>
          )}
          {provider === "mimo" && (
            <>
              <SecretField label="Mimo API Key" isSet={isSet("mimo_api_key")} value={draft.mimo_api_key ?? ""} onChange={(v) => set("mimo_api_key", v)} />
              <Input label="Base URL" value={draft.mimo_base_url} onChange={(e) => set("mimo_base_url", e.target.value)} />
              <Input label="Model" value={draft.mimo_model_name} onChange={(e) => set("mimo_model_name", e.target.value)} />
            </>
          )}
          {provider === "litellm" && (
            <>
              <SecretField label="LiteLLM API Key" isSet={isSet("litellm_api_key")} value={draft.litellm_api_key ?? ""} onChange={(v) => set("litellm_api_key", v)} />
              <Input label="Base URL" value={draft.litellm_base_url} onChange={(e) => set("litellm_base_url", e.target.value)} />
              <Input label="Model" value={draft.litellm_model_name} onChange={(e) => set("litellm_model_name", e.target.value)} />
            </>
          )}
          {provider === "cloudflare" && (
            <>
              <SecretField label="Cloudflare API Key" isSet={isSet("cloudflare_api_key")} value={draft.cloudflare_api_key ?? ""} onChange={(v) => set("cloudflare_api_key", v)} />
              <Input label="Account ID" value={draft.cloudflare_account_id} onChange={(e) => set("cloudflare_account_id", e.target.value)} />
              <Input label="Model" value={draft.cloudflare_model_name} onChange={(e) => set("cloudflare_model_name", e.target.value)} />
            </>
          )}
          {provider === "g4f" && (
            <>
              <Switch label="Enable G4F" checked={enableG4f} onChange={setEnableG4f} />
              <Input label="Model" value={draft.g4f_model_name} onChange={(e) => set("g4f_model_name", e.target.value)} />
            </>
          )}
          {provider === "oneapi" && (
            <>
              <SecretField label="OneAPI API Key" isSet={isSet("oneapi_api_key")} value={draft.oneapi_api_key ?? ""} onChange={(v) => set("oneapi_api_key", v)} />
              <Input label="Base URL" value={draft.oneapi_base_url} onChange={(e) => set("oneapi_base_url", e.target.value)} />
              <Input label="Model" value={draft.oneapi_model_name} onChange={(e) => set("oneapi_model_name", e.target.value)} />
            </>
          )}
          {provider === "ernie" && (
            <>
              <SecretField label="Ernie API Key" isSet={isSet("ernie_api_key")} value={draft.ernie_api_key ?? ""} onChange={(v) => set("ernie_api_key", v)} />
              <SecretField label="Ernie Secret Key" isSet={isSet("ernie_secret_key")} value={draft.ernie_secret_key ?? ""} onChange={(v) => set("ernie_secret_key", v)} />
              <Input label="Base URL" value={draft.ernie_base_url} onChange={(e) => set("ernie_base_url", e.target.value)} />
              <Input label="Model" value={draft.ernie_model_name} onChange={(e) => set("ernie_model_name", e.target.value)} />
            </>
          )}
          {provider === "modelscope" && (
            <>
              <SecretField label="ModelScope API Key" isSet={isSet("modelscope_api_key")} value={draft.modelscope_api_key ?? ""} onChange={(v) => set("modelscope_api_key", v)} />
              <Input label="Base URL" value={draft.modelscope_base_url} onChange={(e) => set("modelscope_base_url", e.target.value)} />
              <Input label="Model" value={draft.modelscope_model_name} onChange={(e) => set("modelscope_model_name", e.target.value)} />
            </>
          )}
          {provider === "pollinations" && (
            <>
              <Input label="Base URL" value={draft.pollinations_base_url} onChange={(e) => set("pollinations_base_url", e.target.value)} />
              <Input label="Model" value={draft.pollinations_model_name} onChange={(e) => set("pollinations_model_name", e.target.value)} />
            </>
          )}
          {provider === "siliconflow" && (
            <SecretField label="SiliconFlow API Key" isSet={isSet("siliconflow_api_key")} value={draft.siliconflow_api_key ?? ""} onChange={(v) => set("siliconflow_api_key", v)} />
          )}
        </CardContent>
        <CardFooter className="flex items-center gap-3">
          <Button onClick={handleSave} disabled={mutation.isPending}>
            {mutation.isPending ? "Сохранение…" : "Сохранить"}
          </Button>
          <SaveFeedback message={msg} />
        </CardFooter>
      </Card>

      {/* SiliconFlow TTS — always visible */}
      <Card>
        <CardHeader>
          <CardTitle>SiliconFlow TTS</CardTitle>
          <CardDescription>API-ключ для синтеза речи через SiliconFlow</CardDescription>
        </CardHeader>
        <CardContent>
          <SecretField
            label="SiliconFlow API Key"
            isSet={Boolean(((cfg?.siliconflow as Record<string, unknown>) ?? {})["siliconflow_api_key_set"])}
            value={draft.siliconflow_api_key ?? ""}
            onChange={(v) => set("siliconflow_api_key", v)}
          />
        </CardContent>
        <CardFooter className="flex items-center gap-3">
          <Button
            onClick={() => {
              const updates: Record<string, unknown> = {};
              if (draft.siliconflow_api_key) updates.siliconflow_api_key = draft.siliconflow_api_key;
              mutation.mutate(updates);
            }}
            disabled={mutation.isPending}
          >
            Сохранить
          </Button>
          <SaveFeedback message={msg} />
        </CardFooter>
      </Card>
    </div>
  );
}

// ─── Voice Panel ──────────────────────────────────────────────────────────────

function VoicePanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const { data: voices } = useQuery({
    queryKey: ["voices"],
    queryFn: () => voicesApi.list().then((r) => r.data.voices),
  });

  const [draft, setDraft] = React.useState<Record<string, string>>({
    voice_name: "",
    voice_volume: "",
    voice_rate: "",
    subtitle_provider: "",
    speech_region: "",
    speech_key: "",
    mimo_api_key: "",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    const azure = (cfg.azure as Record<string, unknown>) ?? {};
    setDraft({
      voice_name: String(app["voice_name"] ?? ""),
      voice_volume: String(app["voice_volume"] ?? ""),
      voice_rate: String(app["voice_rate"] ?? ""),
      subtitle_provider: String(app["subtitle_provider"] ?? ""),
      speech_region: String(azure["speech_region"] ?? ""),
      speech_key: "",
      mimo_api_key: "",
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const azure = (cfg?.azure as Record<string, unknown>) ?? {};
  const appCfg = (cfg?.app as Record<string, unknown>) ?? {};

  const voiceOptions = (Array.isArray(voices) ? voices : []).map((v: VoiceItem) => ({
    value: v.name,
    label: `${v.display_name}${v.gender ? ` (${v.gender})` : ""} — ${v.tts_server}`,
  }));

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  const handleSave = () => {
    const updates: Record<string, unknown> = {
      voice_name: draft.voice_name,
      subtitle_provider: draft.subtitle_provider,
      speech_region: draft.speech_region,
    };
    if (draft.voice_volume) updates.voice_volume = Number(draft.voice_volume);
    if (draft.voice_rate) updates.voice_rate = Number(draft.voice_rate);
    if (draft.speech_key) updates.speech_key = draft.speech_key;
    if (draft.mimo_api_key) updates.mimo_api_key = draft.mimo_api_key;
    mutation.mutate(updates);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.voice.title", "Озвучка (TTS)")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Select
          label={t("settings.voice.provider", "Провайдер субтитров")}
          value={draft.subtitle_provider}
          onChange={(e) => set("subtitle_provider", e.target.value)}
          options={[
            { value: "edge", label: "Edge TTS" },
            { value: "whisper", label: "Whisper" },
          ]}
        />
        {voiceOptions.length > 0 ? (
          <Select
            label={t("settings.voice.name", "Голос")}
            value={draft.voice_name}
            onChange={(e) => set("voice_name", e.target.value)}
            options={voiceOptions}
          />
        ) : (
          <Input
            label={t("settings.voice.name", "Голос")}
            value={draft.voice_name}
            onChange={(e) => set("voice_name", e.target.value)}
          />
        )}
        <Input
          label={t("settings.voice.volume", "Громкость (0–10)")}
          type="number"
          min={0}
          max={10}
          step={0.1}
          value={draft.voice_volume}
          onChange={(e) => set("voice_volume", e.target.value)}
        />
        <Input
          label={t("settings.voice.rate", "Скорость (%)")}
          type="number"
          value={draft.voice_rate}
          onChange={(e) => set("voice_rate", e.target.value)}
          placeholder="+0%"
        />
        <div className="border-t border-border pt-4">
          <p className="text-sm font-medium text-text-muted mb-3">Azure Speech Service</p>
          <div className="flex flex-col gap-3">
            <SecretField
              label="Speech Key"
              isSet={Boolean(azure["speech_key_set"])}
              value={draft.speech_key}
              onChange={(v) => set("speech_key", v)}
            />
            <Input
              label="Speech Region"
              value={draft.speech_region}
              onChange={(e) => set("speech_region", e.target.value)}
              placeholder="eastus"
            />
          </div>
        </div>
        <div className="border-t border-border pt-4">
          <p className="text-sm font-medium text-text-muted mb-3">Mimo TTS</p>
          <SecretField
            label="Mimo API Key"
            isSet={Boolean(appCfg["mimo_api_key_set"])}
            value={draft.mimo_api_key}
            onChange={(v) => set("mimo_api_key", v)}
          />
        </div>
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button onClick={handleSave} disabled={mutation.isPending}>
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Stock Panel ──────────────────────────────────────────────────────────────

function StockPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [draft, setDraft] = React.useState({
    video_source: "pexels",
    pexels_api_keys: "",
    pixabay_api_keys: "",
    material_directory: "",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    const pexels = app["pexels_api_keys"];
    const pixabay = app["pixabay_api_keys"];
    setDraft({
      video_source: String(app["video_source"] ?? "pexels"),
      pexels_api_keys: Array.isArray(pexels)
        ? (pexels as string[]).join(",\n")
        : String(pexels ?? ""),
      pixabay_api_keys: Array.isArray(pixabay)
        ? (pixabay as string[]).join(",\n")
        : String(pixabay ?? ""),
      material_directory: String(app["material_directory"] ?? ""),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  const handleSave = () => {
    const parseKeys = (raw: string): string[] =>
      raw.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
    mutation.mutate({
      video_source: draft.video_source,
      pexels_api_keys: parseKeys(draft.pexels_api_keys),
      pixabay_api_keys: parseKeys(draft.pixabay_api_keys),
      material_directory: draft.material_directory,
    });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.stock.title", "Видеосток")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Select
          label={t("settings.stock.source", "Источник видео")}
          value={draft.video_source}
          onChange={(e) => set("video_source", e.target.value)}
          options={[
            { value: "pexels", label: "Pexels" },
            { value: "pixabay", label: "Pixabay" },
            { value: "local", label: "Локальные файлы" },
            { value: "story", label: "Story (генерация)" },
          ]}
        />
        <Textarea
          label={t("settings.stock.pexels_keys", "Pexels API Keys (по одному или через запятую)")}
          value={draft.pexels_api_keys}
          onChange={(e) => set("pexels_api_keys", e.target.value)}
          rows={3}
          placeholder="key1, key2, ..."
        />
        <Textarea
          label={t("settings.stock.pixabay_keys", "Pixabay API Keys")}
          value={draft.pixabay_api_keys}
          onChange={(e) => set("pixabay_api_keys", e.target.value)}
          rows={3}
          placeholder="key1, key2, ..."
        />
        <Input
          label={t("settings.stock.material_dir", "Папка с материалами")}
          value={draft.material_directory}
          onChange={(e) => set("material_directory", e.target.value)}
          placeholder="/path/to/materials"
        />
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button onClick={handleSave} disabled={mutation.isPending}>
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Subtitles Panel ──────────────────────────────────────────────────────────

function SubtitlesPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const { data: fonts } = useQuery({
    queryKey: ["fonts"],
    queryFn: () => fontsApi.list().then((r) => r.data.fonts),
  });

  const [subtitleEnabled, setSubtitleEnabled] = React.useState(true);
  const [draft, setDraft] = React.useState({
    font_name: "",
    font_size: "36",
    text_fore_color: "#ffffff",
    stroke_color: "#000000",
    stroke_width: "1.5",
    subtitle_position: "bottom",
    custom_position: "0",
    subtitle_provider: "edge",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setSubtitleEnabled(Boolean(app["subtitle_enabled"] ?? true));
    setDraft({
      font_name: String(app["font_name"] ?? ""),
      font_size: String(app["font_size"] ?? "36"),
      text_fore_color: String(app["text_fore_color"] ?? "#ffffff"),
      stroke_color: String(app["stroke_color"] ?? "#000000"),
      stroke_width: String(app["stroke_width"] ?? "1.5"),
      subtitle_position: String(app["subtitle_position"] ?? "bottom"),
      custom_position: String(app["custom_position"] ?? "0"),
      subtitle_provider: String(app["subtitle_provider"] ?? "edge"),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));
  const fontOptions = (Array.isArray(fonts) ? fonts : []).map((f: string) => ({ value: f, label: f }));

  const handleSave = () => {
    const updates: Record<string, unknown> = {
      subtitle_enabled: subtitleEnabled,
      font_name: draft.font_name,
      font_size: Number(draft.font_size),
      text_fore_color: draft.text_fore_color,
      stroke_color: draft.stroke_color,
      stroke_width: Number(draft.stroke_width),
      subtitle_position: draft.subtitle_position,
      subtitle_provider: draft.subtitle_provider,
    };
    if (draft.subtitle_position === "custom") {
      updates.custom_position = Number(draft.custom_position);
    }
    mutation.mutate(updates);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.subtitles.title", "Субтитры")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Switch
          label={t("settings.subtitles.enabled", "Включить субтитры")}
          checked={subtitleEnabled}
          onChange={setSubtitleEnabled}
        />
        <Select
          label={t("settings.subtitles.provider", "Провайдер")}
          value={draft.subtitle_provider}
          onChange={(e) => set("subtitle_provider", e.target.value)}
          options={[
            { value: "edge", label: "Edge TTS" },
            { value: "whisper", label: "Whisper" },
          ]}
        />
        {fontOptions.length > 0 ? (
          <Select
            label={t("settings.subtitles.font", "Шрифт")}
            value={draft.font_name}
            onChange={(e) => set("font_name", e.target.value)}
            options={fontOptions}
          />
        ) : (
          <Input
            label={t("settings.subtitles.font", "Шрифт")}
            value={draft.font_name}
            onChange={(e) => set("font_name", e.target.value)}
          />
        )}
        <Input
          label={t("settings.subtitles.font_size", "Размер шрифта")}
          type="number"
          min={8}
          max={200}
          value={draft.font_size}
          onChange={(e) => set("font_size", e.target.value)}
        />
        <div className="grid grid-cols-2 gap-4">
          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium text-text">
              {t("settings.subtitles.text_color", "Цвет текста")}
            </label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={draft.text_fore_color}
                onChange={(e) => set("text_fore_color", e.target.value)}
                className="h-8 w-12 cursor-pointer rounded border border-border"
              />
              <Input
                value={draft.text_fore_color}
                onChange={(e) => set("text_fore_color", e.target.value)}
                placeholder="#ffffff"
              />
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium text-text">
              {t("settings.subtitles.stroke_color", "Цвет обводки")}
            </label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={draft.stroke_color}
                onChange={(e) => set("stroke_color", e.target.value)}
                className="h-8 w-12 cursor-pointer rounded border border-border"
              />
              <Input
                value={draft.stroke_color}
                onChange={(e) => set("stroke_color", e.target.value)}
                placeholder="#000000"
              />
            </div>
          </div>
        </div>
        <Input
          label={t("settings.subtitles.stroke_width", "Толщина обводки")}
          type="number"
          min={0}
          max={10}
          step={0.5}
          value={draft.stroke_width}
          onChange={(e) => set("stroke_width", e.target.value)}
        />
        <Select
          label={t("settings.subtitles.position", "Позиция")}
          value={draft.subtitle_position}
          onChange={(e) => set("subtitle_position", e.target.value)}
          options={[
            { value: "top", label: "Сверху" },
            { value: "center", label: "По центру" },
            { value: "bottom", label: "Снизу" },
            { value: "custom", label: "Пользовательская" },
          ]}
        />
        {draft.subtitle_position === "custom" && (
          <Input
            label={t("settings.subtitles.custom_position", "Позиция (px от низа)")}
            type="number"
            value={draft.custom_position}
            onChange={(e) => set("custom_position", e.target.value)}
          />
        )}
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button onClick={handleSave} disabled={mutation.isPending}>
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Translation Panel ────────────────────────────────────────────────────────

const AVAILABLE_LANGUAGES = [
  { code: "en", label: "English" },
  { code: "ru", label: "Русский" },
  { code: "es", label: "Español" },
  { code: "pt", label: "Português" },
  { code: "de", label: "Deutsch" },
  { code: "fr", label: "Français" },
];

function TranslationPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [selected, setSelected] = React.useState<string[]>([]);

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    const langs = app["translate_languages"];
    if (Array.isArray(langs)) setSelected(langs as string[]);
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const toggle = (code: string) =>
    setSelected((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.translation.title", "Языки перевода")}</CardTitle>
        <CardDescription>Выберите языки для перевода субтитров</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex flex-wrap gap-2">
          {AVAILABLE_LANGUAGES.map(({ code, label }) => (
            <button
              key={code}
              onClick={() => toggle(code)}
              className={cn(
                "rounded-full border px-3 py-1 text-sm font-medium transition-colors",
                selected.includes(code)
                  ? "border-accent bg-accent/15 text-accent"
                  : "border-border text-text-muted hover:border-accent/50 hover:text-text"
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {selected.length > 0 && (
          <p className="mt-3 text-xs text-text-muted">
            Выбрано: {selected.join(", ")}
          </p>
        )}
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button
          onClick={() => mutation.mutate({ translate_languages: selected })}
          disabled={mutation.isPending}
        >
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Genres Panel ─────────────────────────────────────────────────────────────

interface GenreFormState {
  id: string;
  name: string;
  aspect: string;
  style_prompt: string;
  defaults_json: string;
}

const emptyGenreForm = (): GenreFormState => ({
  id: "",
  name: "",
  aspect: "9:16",
  style_prompt: "",
  defaults_json: "{}",
});

function GenresPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: genres, isLoading, isError } = useQuery({
    queryKey: ["genres"],
    queryFn: () => genresApi.list().then((r) => r.data),
  });

  const [showAddForm, setShowAddForm] = React.useState(false);
  const [addForm, setAddForm] = React.useState<GenreFormState>(emptyGenreForm());
  const [editingId, setEditingId] = React.useState<string | null>(null);
  const [editForm, setEditForm] = React.useState<GenreFormState>(emptyGenreForm());

  const createMutation = useMutation({
    mutationFn: (body: GenreCreateRequest) => genresApi.create(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["genres"] });
      setShowAddForm(false);
      setAddForm(emptyGenreForm());
      show("Жанр создан!");
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, body }: { id: string; body: GenreUpdateRequest }) =>
      genresApi.update(id, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["genres"] });
      setEditingId(null);
      show("Сохранено!");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => genresApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["genres"] }); show("Удалено!"); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки жанров" />;

  const aspectOptions = [
    { value: "9:16", label: "9:16 (вертикальное)" },
    { value: "16:9", label: "16:9 (горизонтальное)" },
    { value: "1:1", label: "1:1 (квадрат)" },
  ];

  const setAdd = (k: keyof GenreFormState, v: string) =>
    setAddForm((f) => ({ ...f, [k]: v }));
  const setEdit = (k: keyof GenreFormState, v: string) =>
    setEditForm((f) => ({ ...f, [k]: v }));

  const handleCreate = () => {
    let defaults: Record<string, unknown> = {};
    try { defaults = JSON.parse(addForm.defaults_json); } catch { /* ignore invalid JSON */ }
    createMutation.mutate({
      id: addForm.id,
      name: addForm.name,
      aspect: addForm.aspect,
      style_prompt: addForm.style_prompt,
      defaults,
    });
  };

  const startEdit = (g: Genre) => {
    setEditingId(g.id);
    setEditForm({
      id: g.id,
      name: g.name,
      aspect: g.aspect,
      style_prompt: g.style_prompt,
      defaults_json: JSON.stringify(g.defaults, null, 2),
    });
  };

  const handleUpdate = () => {
    if (!editingId) return;
    let defaults: Record<string, unknown> = {};
    try { defaults = JSON.parse(editForm.defaults_json); } catch { /* ignore invalid JSON */ }
    updateMutation.mutate({
      id: editingId,
      body: {
        name: editForm.name,
        aspect: editForm.aspect,
        style_prompt: editForm.style_prompt,
        defaults,
      },
    });
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-text">
          {t("settings.genres.title", "Жанры")}
        </h3>
        <Button
          variant="outline"
          size="sm"
          onClick={() => setShowAddForm((v) => !v)}
        >
          {showAddForm ? <IconX size={14} /> : <IconPlus size={14} />}
          <span className="ml-1">{showAddForm ? "Отмена" : "Добавить жанр"}</span>
        </Button>
      </div>

      <SaveFeedback message={msg} />

      {showAddForm && (
        <Card className="border-accent/30">
          <CardHeader>
            <CardTitle className="text-sm">Новый жанр</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <Input label="ID (slug)" value={addForm.id} onChange={(e) => setAdd("id", e.target.value)} placeholder="my-genre" />
            <Input label="Название" value={addForm.name} onChange={(e) => setAdd("name", e.target.value)} />
            <Select label="Формат" value={addForm.aspect} onChange={(e) => setAdd("aspect", e.target.value)} options={aspectOptions} />
            <Textarea label="Style Prompt" value={addForm.style_prompt} onChange={(e) => setAdd("style_prompt", e.target.value)} rows={3} />
            <Textarea label="Defaults (JSON)" value={addForm.defaults_json} onChange={(e) => setAdd("defaults_json", e.target.value)} rows={3} className="font-mono text-xs" />
          </CardContent>
          <CardFooter>
            <Button onClick={handleCreate} disabled={createMutation.isPending || !addForm.id || !addForm.name}>
              {createMutation.isPending ? "Создание…" : "Создать"}
            </Button>
          </CardFooter>
        </Card>
      )}

      {(Array.isArray(genres) ? genres : []).map((g: Genre) => (
        <Card key={g.id}>
          <CardHeader className="pb-2">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2">
                <CardTitle className="text-sm">{g.name}</CardTitle>
                <Badge variant="neutral">{g.aspect}</Badge>
                {g.builtin && <Badge variant="outline">builtin</Badge>}
              </div>
              {!g.builtin && (
                <div className="flex gap-1">
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => editingId === g.id ? setEditingId(null) : startEdit(g)}
                  >
                    {editingId === g.id ? <IconX size={14} /> : <IconEdit size={14} />}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => deleteMutation.mutate(g.id)}
                    disabled={deleteMutation.isPending}
                  >
                    <IconTrash size={14} className="text-red-500" />
                  </Button>
                </div>
              )}
            </div>
            <p className="text-xs text-text-muted font-mono">{g.id}</p>
          </CardHeader>

          {editingId === g.id && (
            <CardContent className="flex flex-col gap-3 border-t border-border pt-3">
              <Input label="Название" value={editForm.name} onChange={(e) => setEdit("name", e.target.value)} />
              <Select label="Формат" value={editForm.aspect} onChange={(e) => setEdit("aspect", e.target.value)} options={aspectOptions} />
              <Textarea label="Style Prompt" value={editForm.style_prompt} onChange={(e) => setEdit("style_prompt", e.target.value)} rows={3} />
              <Textarea label="Defaults (JSON)" value={editForm.defaults_json} onChange={(e) => setEdit("defaults_json", e.target.value)} rows={3} className="font-mono text-xs" />
              <div className="flex gap-2">
                <Button size="sm" onClick={handleUpdate} disabled={updateMutation.isPending}>
                  {updateMutation.isPending ? "…" : "Сохранить"}
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setEditingId(null)}>Отмена</Button>
              </div>
            </CardContent>
          )}

          {editingId !== g.id && g.style_prompt && (
            <CardContent className="pt-0">
              <p className="text-xs text-text-muted line-clamp-2">{g.style_prompt}</p>
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  );
}

// ─── Prompts Panel ────────────────────────────────────────────────────────────

function PromptsPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: prompts, isLoading, isError } = useQuery({
    queryKey: ["prompts"],
    queryFn: () => promptsApi.list().then((r) => r.data),
  });

  const [overrides, setOverrides] = React.useState<Record<string, PromptStepPatch>>({});
  const [expanded, setExpanded] = React.useState<Record<string, boolean>>({});

  const mutation = useMutation({
    mutationFn: (patches: Record<string, PromptStepPatch>) => promptsApi.put(patches),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["prompts"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки промптов" />;

  const steps = Object.entries(prompts ?? {}) as [string, PromptEntry][];

  const getTemplate = (key: string) =>
    overrides[key]?.template !== undefined
      ? (overrides[key].template as string)
      : (prompts?.[key]?.template ?? "");

  const getModel = (key: string) =>
    overrides[key]?.model !== undefined
      ? (overrides[key].model as string)
      : (prompts?.[key]?.model ?? "");

  const setTemplate = (key: string, val: string) =>
    setOverrides((o) => ({ ...o, [key]: { ...o[key], template: val } }));

  const setModel = (key: string, val: string) =>
    setOverrides((o) => ({ ...o, [key]: { ...o[key], model: val } }));

  const resetStep = (key: string) =>
    setOverrides((o) => {
      const next = { ...o };
      delete next[key];
      return next;
    });

  const toggleExpand = (key: string) =>
    setExpanded((e) => ({ ...e, [key]: !e[key] }));

  const isDirty = (key: string) => key in overrides;
  const dirtyCount = Object.keys(overrides).length;

  const handleSave = () => {
    if (dirtyCount === 0) return;
    mutation.mutate(overrides);
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-text">
          {t("settings.prompts.title", "Промпты")}
        </h3>
        <div className="flex items-center gap-3">
          <SaveFeedback message={msg} />
          <Button
            onClick={handleSave}
            disabled={mutation.isPending || dirtyCount === 0}
            size="sm"
          >
            {mutation.isPending
              ? "Сохранение…"
              : `Сохранить${dirtyCount > 0 ? ` (${dirtyCount})` : ""}`}
          </Button>
        </div>
      </div>

      {steps.map(([key, entry]) => (
        <Card key={key} className={isDirty(key) ? "border-accent/40" : ""}>
          <CardHeader className="pb-2">
            <div
              className="flex cursor-pointer items-center justify-between"
              onClick={() => toggleExpand(key)}
            >
              <div className="flex items-center gap-2">
                <CardTitle className="text-sm font-mono">{key}</CardTitle>
                {isDirty(key) && <Badge variant="warning">изменено</Badge>}
              </div>
              {expanded[key] ? <IconChevronUp size={16} /> : <IconChevronDown size={16} />}
            </div>
          </CardHeader>

          {expanded[key] && (
            <CardContent className="flex flex-col gap-3 border-t border-border pt-3">
              <Textarea
                label="Template"
                value={getTemplate(key)}
                onChange={(e) => setTemplate(key, e.target.value)}
                rows={8}
                className="font-mono text-xs"
              />
              <Input
                label="Model override (необязательно)"
                value={getModel(key)}
                onChange={(e) => setModel(key, e.target.value)}
                placeholder={entry.model ?? "Использовать глобальную модель"}
              />
              {isDirty(key) && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => resetStep(key)}
                  className="self-start"
                >
                  <IconRefresh size={14} className="mr-1" />
                  Сбросить
                </Button>
              )}
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  );
}

// ─── Advisor Panel ────────────────────────────────────────────────────────────

function AdvisorPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const { data: providers } = useQuery({
    queryKey: ["llm-providers"],
    queryFn: () => llmApi.providers().then((r) => r.data.providers),
  });

  const { data: ollamaModels } = useQuery({
    queryKey: ["ollama-models"],
    queryFn: () => ollamaApi.models().then((r) => r.data.models),
  });

  const [draft, setDraft] = React.useState({ advisor_provider: "", advisor_model: "" });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setDraft({
      advisor_provider: String(app["advisor_provider"] ?? ""),
      advisor_model: String(app["advisor_model"] ?? ""),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  const providerOptions = (Array.isArray(providers) ? providers : []).map((p: LlmProvider) => ({
    value: p.id,
    label: p.display_name,
  }));

  const ollamaModelOptions = (Array.isArray(ollamaModels) ? ollamaModels : []).map((m: OllamaModelItem) => ({
    value: m.id,
    label: m.name,
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.advisor.title", "Советчик")}</CardTitle>
        <CardDescription>Модель для генерации советов и анализа тематики</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {providerOptions.length > 0 ? (
          <Select
            label={t("settings.advisor.provider", "Провайдер")}
            value={draft.advisor_provider}
            onChange={(e) => set("advisor_provider", e.target.value)}
            options={providerOptions}
          />
        ) : (
          <Input
            label={t("settings.advisor.provider", "Провайдер")}
            value={draft.advisor_provider}
            onChange={(e) => set("advisor_provider", e.target.value)}
          />
        )}
        {draft.advisor_provider === "ollama" && ollamaModelOptions.length > 0 ? (
          <Select
            label={t("settings.advisor.model", "Модель")}
            value={draft.advisor_model}
            onChange={(e) => set("advisor_model", e.target.value)}
            options={ollamaModelOptions}
          />
        ) : (
          <Input
            label={t("settings.advisor.model", "Модель")}
            value={draft.advisor_model}
            onChange={(e) => set("advisor_model", e.target.value)}
            placeholder="gpt-4o"
          />
        )}
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button
          onClick={() =>
            mutation.mutate({
              advisor_provider: draft.advisor_provider,
              advisor_model: draft.advisor_model,
            })
          }
          disabled={mutation.isPending}
        >
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Publish Panel ────────────────────────────────────────────────────────────

function PublishPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [ytDraft, setYtDraft] = React.useState({
    youtube_client_secret_file: "",
    youtube_token_file: "",
    youtube_privacy_status: "private",
    youtube_category_id: "",
    youtube_tags: "",
  });

  const [uploadPostApiKey, setUploadPostApiKey] = React.useState("");
  const [uploadUsername, setUploadUsername] = React.useState("");
  const [uploadPlatforms, setUploadPlatforms] = React.useState<string[]>([]);
  const [uploadEnabled, setUploadEnabled] = React.useState(false);
  const [uploadAutoUpload, setUploadAutoUpload] = React.useState(false);

  const [telegramEnabled, setTelegramEnabled] = React.useState(false);
  const [telegramToken, setTelegramToken] = React.useState("");

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    const telegram = (cfg.telegram as Record<string, unknown>) ?? {};
    setYtDraft({
      youtube_client_secret_file: String(app["youtube_client_secret_file"] ?? ""),
      youtube_token_file: String(app["youtube_token_file"] ?? ""),
      youtube_privacy_status: String(app["youtube_privacy_status"] ?? "private"),
      youtube_category_id: String(app["youtube_category_id"] ?? ""),
      youtube_tags: Array.isArray(app["youtube_tags"])
        ? (app["youtube_tags"] as string[]).join(", ")
        : String(app["youtube_tags"] ?? ""),
    });
    setUploadUsername(String(app["upload_post_username"] ?? ""));
    setUploadPlatforms(
      Array.isArray(app["upload_post_platforms"])
        ? (app["upload_post_platforms"] as string[])
        : []
    );
    setUploadEnabled(Boolean(app["upload_post_enabled"]));
    setUploadAutoUpload(Boolean(app["upload_post_auto_upload"]));
    setTelegramEnabled(Boolean(telegram["telegram_enabled"]));
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const app = (cfg?.app as Record<string, unknown>) ?? {};
  const telegram = (cfg?.telegram as Record<string, unknown>) ?? {};

  const setYt = (k: string, v: string) => setYtDraft((d) => ({ ...d, [k]: v }));

  const togglePlatform = (p: string) =>
    setUploadPlatforms((prev) =>
      prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]
    );

  const handleSaveYouTube = () => {
    mutation.mutate({
      youtube_client_secret_file: ytDraft.youtube_client_secret_file,
      youtube_token_file: ytDraft.youtube_token_file,
      youtube_privacy_status: ytDraft.youtube_privacy_status,
      youtube_category_id: ytDraft.youtube_category_id,
      youtube_tags: ytDraft.youtube_tags.split(",").map((s) => s.trim()).filter(Boolean),
    });
  };

  const handleSaveUpload = () => {
    const updates: Record<string, unknown> = {
      upload_post_enabled: uploadEnabled,
      upload_post_username: uploadUsername,
      upload_post_platforms: uploadPlatforms,
      upload_post_auto_upload: uploadAutoUpload,
    };
    if (uploadPostApiKey) updates.upload_post_api_key = uploadPostApiKey;
    mutation.mutate(updates);
  };

  const handleSaveTelegram = () => {
    const updates: Record<string, unknown> = { telegram_enabled: telegramEnabled };
    if (telegramToken) updates.telegram_bot_token = telegramToken;
    mutation.mutate(updates);
  };

  return (
    <div className="flex flex-col gap-6">
      <SaveFeedback message={msg} />

      <Card>
        <CardHeader>
          <CardTitle>{t("settings.publish.youtube_title", "YouTube")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <Input
            label="Client Secret File"
            value={ytDraft.youtube_client_secret_file}
            onChange={(e) => setYt("youtube_client_secret_file", e.target.value)}
            placeholder="/path/to/client_secret.json"
          />
          <Input
            label="Token File"
            value={ytDraft.youtube_token_file}
            onChange={(e) => setYt("youtube_token_file", e.target.value)}
            placeholder="/path/to/token.json"
          />
          <Select
            label="Privacy Status"
            value={ytDraft.youtube_privacy_status}
            onChange={(e) => setYt("youtube_privacy_status", e.target.value)}
            options={[
              { value: "private", label: "Приватное" },
              { value: "unlisted", label: "По ссылке" },
              { value: "public", label: "Публичное" },
            ]}
          />
          <Input
            label="Category ID"
            value={ytDraft.youtube_category_id}
            onChange={(e) => setYt("youtube_category_id", e.target.value)}
            placeholder="22"
          />
          <Input
            label="Tags (через запятую)"
            value={ytDraft.youtube_tags}
            onChange={(e) => setYt("youtube_tags", e.target.value)}
            placeholder="tag1, tag2, tag3"
          />
        </CardContent>
        <CardFooter>
          <Button onClick={handleSaveYouTube} disabled={mutation.isPending}>Сохранить</Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("settings.publish.upload_title", "Авто-публикация")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <Switch label="Включить авто-публикацию" checked={uploadEnabled} onChange={setUploadEnabled} />
          <SecretField
            label="Upload-Post API Key"
            isSet={Boolean(app["upload_post_api_key_set"])}
            value={uploadPostApiKey}
            onChange={setUploadPostApiKey}
          />
          <Input
            label="Username"
            value={uploadUsername}
            onChange={(e) => setUploadUsername(e.target.value)}
          />
          <div className="flex flex-col gap-1">
            <label className="text-sm font-medium text-text">Платформы</label>
            <div className="flex gap-3">
              {["tiktok", "instagram"].map((p) => (
                <label key={p} className="flex cursor-pointer items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={uploadPlatforms.includes(p)}
                    onChange={() => togglePlatform(p)}
                    className="rounded border-border"
                  />
                  {p.charAt(0).toUpperCase() + p.slice(1)}
                </label>
              ))}
            </div>
          </div>
          <Switch label="Авто-загрузка при завершении задачи" checked={uploadAutoUpload} onChange={setUploadAutoUpload} />
        </CardContent>
        <CardFooter>
          <Button onClick={handleSaveUpload} disabled={mutation.isPending}>Сохранить</Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("settings.publish.telegram_title", "Telegram")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <Switch label="Включить Telegram-бота" checked={telegramEnabled} onChange={setTelegramEnabled} />
          <SecretField
            label="Bot Token"
            isSet={Boolean(telegram["telegram_bot_token_set"])}
            value={telegramToken}
            onChange={setTelegramToken}
          />
        </CardContent>
        <CardFooter>
          <Button onClick={handleSaveTelegram} disabled={mutation.isPending}>Сохранить</Button>
        </CardFooter>
      </Card>
    </div>
  );
}

// ─── Whisper Panel ────────────────────────────────────────────────────────────

function WhisperPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [draft, setDraft] = React.useState({
    whisper_model_size: "base",
    whisper_device: "CPU",
    whisper_compute_type: "int8",
    whisper_language: "",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const whisper = (cfg.whisper as Record<string, unknown>) ?? {};
    setDraft({
      whisper_model_size: String(whisper["whisper_model_size"] ?? "base"),
      whisper_device: String(whisper["whisper_device"] ?? "CPU"),
      whisper_compute_type: String(whisper["whisper_compute_type"] ?? "int8"),
      whisper_language: String(whisper["whisper_language"] ?? ""),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.whisper.title", "Whisper ASR")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Select
          label={t("settings.whisper.model_size", "Размер модели")}
          value={draft.whisper_model_size}
          onChange={(e) => set("whisper_model_size", e.target.value)}
          options={[
            { value: "tiny", label: "Tiny" },
            { value: "base", label: "Base" },
            { value: "small", label: "Small" },
            { value: "medium", label: "Medium" },
            { value: "large-v2", label: "Large v2" },
            { value: "large-v3", label: "Large v3" },
          ]}
        />
        <Select
          label={t("settings.whisper.device", "Устройство")}
          value={draft.whisper_device}
          onChange={(e) => set("whisper_device", e.target.value)}
          options={[
            { value: "CPU", label: "CPU" },
            { value: "cuda", label: "CUDA (GPU)" },
          ]}
        />
        <Select
          label={t("settings.whisper.compute_type", "Тип вычислений")}
          value={draft.whisper_compute_type}
          onChange={(e) => set("whisper_compute_type", e.target.value)}
          options={[
            { value: "int8", label: "int8" },
            { value: "float16", label: "float16" },
            { value: "int8_float16", label: "int8_float16" },
          ]}
        />
        <Input
          label={t("settings.whisper.language", "Язык (оставьте пустым для авто)")}
          value={draft.whisper_language}
          onChange={(e) => set("whisper_language", e.target.value)}
          placeholder="ru, en, …"
        />
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button
          onClick={() => mutation.mutate({ ...draft })}
          disabled={mutation.isPending}
        >
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Network Panel ────────────────────────────────────────────────────────────

function NetworkPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [tlsVerify, setTlsVerify] = React.useState(true);
  const [draft, setDraft] = React.useState({
    proxy_http: "",
    proxy_https: "",
    edge_tts_timeout: "30",
    endpoint: "",
    listen_host: "0.0.0.0",
    listen_port: "8080",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const proxy = (cfg.proxy as Record<string, unknown>) ?? {};
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setTlsVerify(Boolean(app["tls_verify"] ?? true));
    setDraft({
      proxy_http: String(proxy["proxy_http"] ?? ""),
      proxy_https: String(proxy["proxy_https"] ?? ""),
      edge_tts_timeout: String(app["edge_tts_timeout"] ?? "30"),
      endpoint: String(app["endpoint"] ?? ""),
      listen_host: String(app["listen_host"] ?? "0.0.0.0"),
      listen_port: String(app["listen_port"] ?? "8080"),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.network.title", "Сеть")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Input
          label={t("settings.network.proxy_http", "HTTP Proxy")}
          value={draft.proxy_http}
          onChange={(e) => set("proxy_http", e.target.value)}
          placeholder="http://proxy:8080"
        />
        <Input
          label={t("settings.network.proxy_https", "HTTPS Proxy")}
          value={draft.proxy_https}
          onChange={(e) => set("proxy_https", e.target.value)}
          placeholder="http://proxy:8080"
        />
        <Switch
          label={t("settings.network.tls_verify", "Проверять TLS сертификаты")}
          checked={tlsVerify}
          onChange={setTlsVerify}
        />
        <Input
          label={t("settings.network.edge_tts_timeout", "Edge TTS Timeout (сек)")}
          type="number"
          min={5}
          max={300}
          value={draft.edge_tts_timeout}
          onChange={(e) => set("edge_tts_timeout", e.target.value)}
        />
        <Input
          label={t("settings.network.endpoint", "Endpoint URL")}
          value={draft.endpoint}
          onChange={(e) => set("endpoint", e.target.value)}
          placeholder="http://127.0.0.1:8080"
        />
        <div className="grid grid-cols-2 gap-4">
          <Input
            label={t("settings.network.listen_host", "Listen Host")}
            value={draft.listen_host}
            onChange={(e) => set("listen_host", e.target.value)}
          />
          <Input
            label={t("settings.network.listen_port", "Listen Port")}
            type="number"
            value={draft.listen_port}
            onChange={(e) => set("listen_port", e.target.value)}
          />
        </div>
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button
          onClick={() =>
            mutation.mutate({
              proxy_http: draft.proxy_http,
              proxy_https: draft.proxy_https,
              tls_verify: tlsVerify,
              edge_tts_timeout: Number(draft.edge_tts_timeout),
              endpoint: draft.endpoint,
              listen_host: draft.listen_host,
              listen_port: Number(draft.listen_port),
            })
          }
          disabled={mutation.isPending}
        >
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── Tasks Panel ──────────────────────────────────────────────────────────────

function TasksPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [enableRedis, setEnableRedis] = React.useState(false);
  const [draft, setDraft] = React.useState({
    max_concurrent_tasks: "2",
    max_queued_tasks: "10",
    redis_host: "localhost",
    redis_port: "6379",
    redis_db: "0",
    redis_password: "",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setEnableRedis(Boolean(app["enable_redis"]));
    setDraft({
      max_concurrent_tasks: String(app["max_concurrent_tasks"] ?? "2"),
      max_queued_tasks: String(app["max_queued_tasks"] ?? "10"),
      redis_host: String(app["redis_host"] ?? "localhost"),
      redis_port: String(app["redis_port"] ?? "6379"),
      redis_db: String(app["redis_db"] ?? "0"),
      redis_password: "",
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const app = (cfg?.app as Record<string, unknown>) ?? {};
  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  const handleSave = () => {
    const updates: Record<string, unknown> = {
      max_concurrent_tasks: Number(draft.max_concurrent_tasks),
      max_queued_tasks: Number(draft.max_queued_tasks),
      enable_redis: enableRedis,
      redis_host: draft.redis_host,
      redis_port: Number(draft.redis_port),
      redis_db: Number(draft.redis_db),
    };
    if (draft.redis_password) updates.redis_password = draft.redis_password;
    mutation.mutate(updates);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("settings.tasks.title", "Задачи и очередь")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Input
          label={t("settings.tasks.max_concurrent", "Макс. одновременных задач")}
          type="number"
          min={1}
          max={20}
          value={draft.max_concurrent_tasks}
          onChange={(e) => set("max_concurrent_tasks", e.target.value)}
        />
        <Input
          label={t("settings.tasks.max_queued", "Макс. задач в очереди")}
          type="number"
          min={0}
          max={100}
          value={draft.max_queued_tasks}
          onChange={(e) => set("max_queued_tasks", e.target.value)}
        />
        <div className="border-t border-border pt-4">
          <p className="text-sm font-medium text-text-muted mb-3">Redis</p>
          <div className="flex flex-col gap-3">
            <Switch label="Использовать Redis" checked={enableRedis} onChange={setEnableRedis} />
            <Input
              label="Host"
              value={draft.redis_host}
              onChange={(e) => set("redis_host", e.target.value)}
            />
            <div className="grid grid-cols-2 gap-4">
              <Input
                label="Port"
                type="number"
                value={draft.redis_port}
                onChange={(e) => set("redis_port", e.target.value)}
              />
              <Input
                label="DB"
                type="number"
                min={0}
                value={draft.redis_db}
                onChange={(e) => set("redis_db", e.target.value)}
              />
            </div>
            <SecretField
              label="Password"
              isSet={Boolean(app["redis_password_set"])}
              value={draft.redis_password}
              onChange={(v) => set("redis_password", v)}
            />
          </div>
        </div>
      </CardContent>
      <CardFooter className="flex items-center gap-3">
        <Button onClick={handleSave} disabled={mutation.isPending}>
          {mutation.isPending ? "Сохранение…" : "Сохранить"}
        </Button>
        <SaveFeedback message={msg} />
      </CardFooter>
    </Card>
  );
}

// ─── App Panel ────────────────────────────────────────────────────────────────

function AppPanel() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const { msg, show } = useSaveFeedback();

  const { data: cfg, isLoading, isError } = useQuery({
    queryKey: ["config"],
    queryFn: () => configApi.get().then((r) => r.data),
  });

  const [hideLog, setHideLog] = React.useState(false);
  const [hideConfig, setHideConfig] = React.useState(false);
  const [tlsVerify, setTlsVerify] = React.useState(true);
  const [draft, setDraft] = React.useState({
    language: "en",
    ffmpeg_path: "",
    imagemagick_path: "",
    video_codec: "libx264",
    n_threads: "4",
    material_directory: "",
    edge_tts_timeout: "30",
  });

  React.useEffect(() => {
    if (!cfg) return;
    const app = (cfg.app as Record<string, unknown>) ?? {};
    setHideLog(Boolean(app["hide_log"]));
    setHideConfig(Boolean(app["hide_config"]));
    setTlsVerify(Boolean(app["tls_verify"] ?? true));
    setDraft({
      language: String(app["language"] ?? "en"),
      ffmpeg_path: String(app["ffmpeg_path"] ?? ""),
      imagemagick_path: String(app["imagemagick_path"] ?? ""),
      video_codec: String(app["video_codec"] ?? "libx264"),
      n_threads: String(app["n_threads"] ?? "4"),
      material_directory: String(app["material_directory"] ?? ""),
      edge_tts_timeout: String(app["edge_tts_timeout"] ?? "30"),
    });
  }, [cfg]);

  const mutation = useMutation({
    mutationFn: (updates: Record<string, unknown>) => configApi.put(updates),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["config"] }); show(); },
  });

  if (isLoading) return <LoadingState />;
  if (isError) return <ErrorState message="Ошибка загрузки конфигурации" />;

  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));

  const handleSave = () => {
    mutation.mutate({
      language: draft.language,
      hide_log: hideLog,
      hide_config: hideConfig,
      tls_verify: tlsVerify,
      ffmpeg_path: draft.ffmpeg_path,
      imagemagick_path: draft.imagemagick_path,
      video_codec: draft.video_codec,
      n_threads: Number(draft.n_threads),
      material_directory: draft.material_directory,
      edge_tts_timeout: Number(draft.edge_tts_timeout),
    });
  };

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("settings.app.title", "Приложение")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {/* API Key — read-only notice */}
          <div className="flex flex-col gap-1 rounded-lg border border-border bg-surface p-3">
            <div className="flex items-center gap-2">
              <IconKey size={14} className="text-text-muted" />
              <span className="text-sm font-medium text-text">API-ключ сервера</span>
            </div>
            <p className="text-xs text-text-muted">
              API-ключ можно изменить только в <code className="font-mono">config.toml</code>
            </p>
          </div>

          <Select
            label={t("settings.app.language", "Язык интерфейса")}
            value={draft.language}
            onChange={(e) => set("language", e.target.value)}
            options={[
              { value: "en", label: "English" },
              { value: "ru", label: "Русский" },
            ]}
          />
          <Switch label={t("settings.app.hide_log", "Скрыть лог задачи")} checked={hideLog} onChange={setHideLog} />
          <Switch label={t("settings.app.hide_config", "Скрыть секцию конфигурации")} checked={hideConfig} onChange={setHideConfig} />
          <Switch label={t("settings.app.tls_verify", "Проверять TLS")} checked={tlsVerify} onChange={setTlsVerify} />

          <div className="border-t border-border pt-4">
            <p className="text-sm font-medium text-text-muted mb-3">Инструменты</p>
            <div className="flex flex-col gap-3">
              <Input
                label="FFmpeg Path"
                value={draft.ffmpeg_path}
                onChange={(e) => set("ffmpeg_path", e.target.value)}
                placeholder="ffmpeg"
              />
              <Input
                label="ImageMagick Path"
                value={draft.imagemagick_path}
                onChange={(e) => set("imagemagick_path", e.target.value)}
                placeholder="magick"
              />
            </div>
          </div>

          <div className="border-t border-border pt-4">
            <p className="text-sm font-medium text-text-muted mb-3">Рендеринг</p>
            <div className="flex flex-col gap-3">
              <Select
                label="Video Codec"
                value={draft.video_codec}
                onChange={(e) => set("video_codec", e.target.value)}
                options={[
                  { value: "libx264", label: "H.264 (libx264)" },
                  { value: "libx265", label: "H.265 (libx265)" },
                  { value: "h264_nvenc", label: "H.264 NVENC (GPU)" },
                  { value: "hevc_nvenc", label: "H.265 NVENC (GPU)" },
                  { value: "h264_videotoolbox", label: "H.264 VideoToolbox (Apple)" },
                ]}
              />
              <Input
                label="Потоков (n_threads)"
                type="number"
                min={1}
                max={64}
                value={draft.n_threads}
                onChange={(e) => set("n_threads", e.target.value)}
              />
            </div>
          </div>

          <div className="border-t border-border pt-4">
            <p className="text-sm font-medium text-text-muted mb-3">Хранилище</p>
            <div className="flex flex-col gap-3">
              <Input
                label="Папка с материалами"
                value={draft.material_directory}
                onChange={(e) => set("material_directory", e.target.value)}
              />
              <Input
                label="Edge TTS Timeout (сек)"
                type="number"
                value={draft.edge_tts_timeout}
                onChange={(e) => set("edge_tts_timeout", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex items-center gap-3">
          <Button onClick={handleSave} disabled={mutation.isPending}>
            {mutation.isPending ? "Сохранение…" : "Сохранить"}
          </Button>
          <SaveFeedback message={msg} />
        </CardFooter>
      </Card>
    </div>
  );
}

// ─── Categories constant & panel map ─────────────────────────────────────────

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

const PANELS: Record<CategoryKey, React.ComponentType> = {
  llm: LlmPanel,
  voice: VoicePanel,
  stock: StockPanel,
  subtitles: SubtitlesPanel,
  translation: TranslationPanel,
  genres: GenresPanel,
  prompts: PromptsPanel,
  advisor: AdvisorPanel,
  publish: PublishPanel,
  whisper: WhisperPanel,
  network: NetworkPanel,
  tasks: TasksPanel,
  app: AppPanel,
};

// ─── Main Settings component ──────────────────────────────────────────────────

export default function Settings() {
  const { t } = useTranslation();
  const [active, setActive] = React.useState<CategoryKey>("llm");

  const ActivePanel = PANELS[active];
  const activeCategory = CATEGORIES.find((c) => c.key === active);

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-xl font-bold text-text">{t("settings.title", "Настройки")}</h1>

      <div className="flex gap-6">
        {/* ── Category sidebar ── */}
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

        {/* ── Active panel ── */}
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
          <ActivePanel />
        </section>
      </div>
    </div>
  );
}
