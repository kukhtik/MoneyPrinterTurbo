import * as React from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { IconSparkles, IconPlayerPlay } from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  tasksApi,
  topicGenerateApi,
  configApi,
  llmApi,
  type Genre,
  type TaskVideoRequest,
} from "@/lib/api";
import { Switch } from "@/components/ui/switch";
import { GenreBar } from "@/components/create/GenreBar";
import { GenreCreateDialog } from "@/components/create/GenreCreateDialog";
import { ScriptSection } from "@/components/create/ScriptSection";
import { ParamsSection, type VideoParams } from "@/components/create/ParamsSection";
import { SubtitleSection } from "@/components/create/SubtitleSection";
import { LivePanel } from "@/components/create/LivePanel";
import { AdvisorPanel } from "@/components/create/AdvisorPanel";
import { WarningBanner, type WarningItem } from "@/components/create/WarningBanner";

const DEFAULT_PARAMS: VideoParams = {
  language: "en",
  videoSource: "pexels",
  videoAspect: "9:16",
  clipDuration: 5,
  voiceName: "",
  voiceEngine: "edge",
  bgmVolume: 0.5,
  subtitleEnabled: true,
  subtitleFontName: "",
  paragraphNumber: 3,
};

export default function Create() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [subject, setSubject] = React.useState("");
  const [script, setScript] = React.useState("");
  const [terms, setTerms] = React.useState<string[]>([]);
  const [params, setParams] = React.useState<VideoParams>(DEFAULT_PARAMS);
  const [subtitleFontSize, setSubtitleFontSize] = React.useState(36);
  const [subtitleColor, setSubtitleColor] = React.useState("#ffffff");

  const [selectedGenre, setSelectedGenre] = React.useState<Genre | null>(null);
  const [fiction, setFiction] = React.useState(false);
  const [genreDialogOpen, setGenreDialogOpen] = React.useState(false);
  const [activeTab, setActiveTab] = React.useState("live");
  const [taskId, setTaskId] = React.useState<string | null>(null);

  const paramsSectionRef = React.useRef<HTMLDivElement>(null);

  // Config + providers for warnings
  // Both return wrapped responses: {status, message, data: ...}
  const { data: configEnvelope } = useQuery({
    queryKey: ["config"],
    queryFn: configApi.get,
    staleTime: 60_000,
  });
  const appConfig = configEnvelope?.data;

  const { data: providersEnvelope } = useQuery({
    queryKey: ["llm-providers"],
    queryFn: llmApi.providers,
    staleTime: 300_000,
  });
  // providers are nested under data.providers
  const llmProviders = (providersEnvelope?.data as { providers?: Array<{ id: string; display_name: string }> } | undefined)?.providers ?? [];

  // Build warnings
  const warnings = React.useMemo<WarningItem[]>(() => {
    const result: WarningItem[] = [];

    // Voice language mismatch
    if (params.voiceName) {
      const voiceLower = params.voiceName.toLowerCase();
      const langPrefix = params.language.toLowerCase().split("-")[0];
      const hasLangCode = /[a-z]{2}-[a-z]{2}/i.test(params.voiceName);
      if (hasLangCode && !voiceLower.includes(langPrefix)) {
        result.push({
          id: "voice_lang_mismatch",
          type: "warning",
          message: t("create.warnings.voiceLangMismatch"),
          action: {
            label: t("create.quickFix.switchVoice"),
            onClick: () => {
              paramsSectionRef.current?.scrollIntoView({ behavior: "smooth" });
            },
          },
        });
      }
    }

    // Missing LLM key — check app section of safe config view
    if (appConfig && llmProviders.length > 0) {
      const appSection = (appConfig as { app?: Record<string, unknown> }).app ?? appConfig as Record<string, unknown>;
      const llmProvider = appSection["llm_provider"] as string | undefined;
      const llmModel = appSection["llm_model"] as string | undefined;
      const providerExists = llmProviders.some((p) => p.id === llmProvider);
      if (providerExists && (!llmModel || llmModel === "")) {
        result.push({
          id: "missing_llm_key",
          type: "error",
          message: t("create.warnings.missingLlmKey"),
          action: {
            label: t("create.quickFix.goSettings"),
            onClick: () => navigate("/settings"),
          },
        });
      }
    }

    // Local source hint
    if (params.videoSource === "local") {
      result.push({
        id: "local_source_hint",
        type: "info",
        message: t("create.warnings.localSourceHint"),
      });
    }

    return result;
  }, [params.voiceName, params.language, params.videoSource, appConfig, llmProviders, t, navigate]);

  // Apply genre defaults
  const handleGenreSelect = (genre: Genre | null) => {
    setSelectedGenre(genre);
    if (genre?.defaults) {
      const d = genre.defaults;
      setFiction(Boolean(d["fiction"]));
      setParams((prev) => ({
        ...prev,
        language: (d["video_language"] as string | undefined) ?? prev.language,
        videoSource: (d["video_source"] as string | undefined) ?? prev.videoSource,
        videoAspect: (d["video_aspect"] as VideoParams["videoAspect"] | undefined) ?? prev.videoAspect,
        clipDuration: (d["video_clip_duration"] as number | undefined) ?? prev.clipDuration,
        voiceName: (d["voice_name"] as string | undefined) ?? prev.voiceName,
        bgmVolume: (d["bgm_volume"] as number | undefined) ?? prev.bgmVolume,
        subtitleEnabled: (d["subtitle_enabled"] as boolean | undefined) ?? prev.subtitleEnabled,
        subtitleFontName: (d["subtitle_font_name"] as string | undefined) ?? prev.subtitleFontName,
        paragraphNumber: (d["paragraph_number"] as number | undefined) ?? prev.paragraphNumber,
      }));
      if (d["subtitle_font_size"] !== undefined) {
        setSubtitleFontSize(d["subtitle_font_size"] as number);
      }
      if (d["subtitle_color"] !== undefined) {
        setSubtitleColor(d["subtitle_color"] as string);
      }
    }
  };

  // "Придумай" — generate topic via POST /api/v1/topics
  // Backend requires niche (not subject); map the current subject as the niche hint.
  const topicMutation = useMutation({
    mutationFn: () =>
      topicGenerateApi.generate({
        niche: subject.trim() || (selectedGenre?.defaults?.niche as string | undefined) || "general",
        count: 1,
        language: params.language,
      }),
    onSuccess: (res) => {
      const topics = res.data?.topics;
      if (topics && topics[0]) setSubject(topics[0]);
    },
  });

  // Generate video via POST /api/v1/videos (NOT /tasks)
  // Backend returns {status, message, data: {task_id: string}}
  const createTaskMutation = useMutation({
    mutationFn: () => {
      const req: TaskVideoRequest = {
        video_subject: subject,
        video_script: script || undefined,
        video_language: params.language,
        voice_name: params.voiceName || undefined,
        video_terms: terms.length > 0 ? terms : undefined,
        video_aspect: params.videoAspect,
        video_clip_duration: params.clipDuration,
        video_source: params.videoSource,
        bgm_volume: params.bgmVolume,
        subtitle_enabled: params.subtitleEnabled,
        font_name: params.subtitleFontName || undefined,
        font_size: subtitleFontSize,
        text_fore_color: subtitleColor,
        paragraph_number: params.paragraphNumber,
        style_prompt: selectedGenre?.style_prompt || undefined,
        fiction,
        genre_id: selectedGenre?.id,
      };
      return tasksApi.create(req);
    },
    onSuccess: (res) => {
      // Backend returns {data: {task_id: "..."}}
      const newTaskId = res.data?.task_id;
      if (newTaskId) {
        setTaskId(newTaskId);
        setActiveTab("live");
      }
    },
  });

  const handleReset = () => {
    setTaskId(null);
    setActiveTab("live");
  };

  const canGenerate = subject.trim().length > 0 && !createTaskMutation.isPending;

  return (
    <div className="flex flex-col gap-4">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-text">{t("create.title")}</h1>
      </div>

      {/* Genre bar */}
      <GenreBar
        selectedId={selectedGenre?.id ?? null}
        onSelect={handleGenreSelect}
        onCreateClick={() => setGenreDialogOpen(true)}
      />

      <div className="flex items-center gap-3 rounded-md border border-border bg-surface/50 px-3 py-2">
        <Switch label="Выдумка" checked={fiction} onChange={setFiction} />
        <span className="text-xs text-text-muted">
          {fiction
            ? "Креативный сюжет без Wikipedia — для вымышленных тем."
            : "Документальный режим: сюжет на фактах из Wikipedia."}
        </span>
      </div>

      <GenreCreateDialog
        open={genreDialogOpen}
        onClose={() => setGenreDialogOpen(false)}
        onCreated={(genre) => {
          setGenreDialogOpen(false);
          handleGenreSelect(genre);
        }}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left pane */}
        <div className="lg:col-span-2 flex flex-col gap-4">
          {/* Subject */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                {t("create.subjectLabel")}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex gap-2">
                <Input
                  placeholder={t("create.subjectPlaceholder")}
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="flex-1"
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => topicMutation.mutate()}
                  disabled={topicMutation.isPending}
                >
                  <IconSparkles size={14} />
                  {topicMutation.isPending
                    ? t("create.topicGenerating")
                    : t("create.topicGenerate")}
                </Button>
              </div>
              {topicMutation.isError && (
                <p className="mt-1 text-xs text-danger">
                  {(topicMutation.error as Error).message}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Script + terms */}
          <ScriptSection
            subject={subject}
            language={params.language}
            script={script}
            onScriptChange={setScript}
            terms={terms}
            onTermsChange={setTerms}
          />

          {/* Subtitles */}
          <SubtitleSection
            enabled={params.subtitleEnabled}
            onEnabledChange={(v) => setParams((p) => ({ ...p, subtitleEnabled: v }))}
            fontName={params.subtitleFontName}
            onFontChange={(f) => setParams((p) => ({ ...p, subtitleFontName: f }))}
            fontSize={subtitleFontSize}
            onFontSizeChange={setSubtitleFontSize}
            color={subtitleColor}
            onColorChange={setSubtitleColor}
          />

          {/* Warnings */}
          <WarningBanner warnings={warnings} />

          {/* Params */}
          <div ref={paramsSectionRef}>
            <ParamsSection params={params} onChange={setParams} />
          </div>

          {/* Generate button */}
          <Button
            size="lg"
            onClick={() => createTaskMutation.mutate()}
            disabled={!canGenerate}
            className="w-full"
          >
            <IconPlayerPlay size={18} />
            {createTaskMutation.isPending
              ? t("common.loading")
              : t("create.generateVideo")}
          </Button>

          {createTaskMutation.isError && (
            <p className="text-xs text-danger">
              {(createTaskMutation.error as Error).message}
            </p>
          )}
        </div>

        {/* Right pane — sticky */}
        <div className="lg:col-span-1">
          <div className="sticky top-4">
            <Tabs
              value={activeTab}
              onValueChange={setActiveTab}
              defaultValue="live"
            >
              <TabsList>
                <TabsTrigger value="live">{t("create.liveTab")}</TabsTrigger>
                <TabsTrigger value="advisor">{t("create.advisorTab")}</TabsTrigger>
              </TabsList>
              <TabsContent value="live">
                <Card>
                  <CardContent className="pt-4">
                    <LivePanel taskId={taskId} onReset={handleReset} />
                  </CardContent>
                </Card>
              </TabsContent>
              <TabsContent value="advisor">
                <Card>
                  <CardContent className="pt-4">
                    <AdvisorPanel
                      subject={subject}
                      language={params.language}
                      terms={terms}
                    />
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          </div>
        </div>
      </div>
    </div>
  );
}
