import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { IconPlayerPlay } from "@tabler/icons-react";
import { voicesApi, fontsApi, type VoiceItem } from "@/lib/api";
import { Select } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { HelpTip } from "./HelpTip";

export interface VideoParams {
  language: string;
  videoSource: string;
  videoAspect: "9:16" | "16:9" | "1:1";
  clipDuration: number;
  voiceName: string;
  voiceEngine: string;
  bgmVolume: number;
  subtitleEnabled: boolean;
  subtitleFontName: string;
  paragraphNumber: number;
}

const LANGUAGE_OPTIONS = [
  { value: "en", label: "English" },
  { value: "ru", label: "Русский" },
  { value: "zh-CN", label: "中文 (简体)" },
  { value: "de", label: "Deutsch" },
  { value: "fr", label: "Français" },
  { value: "es", label: "Español" },
  { value: "ja", label: "日本語" },
  { value: "ko", label: "한국어" },
];

const SOURCE_OPTIONS = [
  { value: "pexels", label: "Pexels" },
  { value: "pixabay", label: "Pixabay" },
  { value: "local", label: "Local" },
];

const ASPECT_OPTIONS = [
  { value: "9:16", label: "9:16 (Portrait)" },
  { value: "16:9", label: "16:9 (Landscape)" },
  { value: "1:1", label: "1:1 (Square)" },
];

const PARAGRAPH_OPTIONS = [1, 2, 3, 4, 5].map((n) => ({
  value: String(n),
  label: String(n),
}));

const VOICE_ENGINE_OPTIONS = [
  { value: "edge", label: "Edge TTS" },
  { value: "azure", label: "Azure" },
  { value: "openai", label: "OpenAI" },
  { value: "elevenlabs", label: "ElevenLabs" },
];

interface ParamsSectionProps {
  params: VideoParams;
  onChange: (p: VideoParams) => void;
}

export function ParamsSection({ params, onChange }: ParamsSectionProps) {
  const { t } = useTranslation();
  const [audioUrl, setAudioUrl] = React.useState<string | null>(null);
  const audioRef = React.useRef<HTMLAudioElement | null>(null);

  const set = <K extends keyof VideoParams>(key: K, value: VideoParams[K]) =>
    onChange({ ...params, [key]: value });

  // GET /api/v1/voices returns BackendEnvelope<{voices: VoiceItem[]}>; unwrap
  const { data: voicesEnvelope, isLoading: voicesLoading } = useQuery({
    queryKey: ["voices", params.voiceEngine],
    queryFn: voicesApi.list,
    staleTime: 60_000,
  });
  // Backend returns {voices: [...]} or the list may be at data.voices or data directly
  const voicesRaw = voicesEnvelope?.data;
  const voices: VoiceItem[] = Array.isArray(voicesRaw)
    ? (voicesRaw as VoiceItem[])
    : Array.isArray((voicesRaw as { voices?: VoiceItem[] } | undefined)?.voices)
    ? ((voicesRaw as { voices: VoiceItem[] }).voices)
    : [];

  // GET /api/v1/fonts returns BackendEnvelope<{fonts: string[]}>; unwrap
  const { data: fontsEnvelope, isLoading: fontsLoading } = useQuery({
    queryKey: ["fonts"],
    queryFn: fontsApi.list,
    staleTime: 300_000,
  });
  const fontsRaw = fontsEnvelope?.data;
  const fontNames: string[] = Array.isArray(fontsRaw)
    ? (fontsRaw as string[])
    : Array.isArray((fontsRaw as { fonts?: string[] } | undefined)?.fonts)
    ? ((fontsRaw as { fonts: string[] }).fonts)
    : [];

  const voiceOptions = [
    { value: "", label: "— Select voice —" },
    ...voices.map((v) => ({
      value: v.name,
      // VoiceItem has display_name, gender, tts_server (no language field)
      label: `${v.display_name ?? v.name}${v.gender ? ` (${v.gender})` : ""}`,
    })),
  ];

  const fontOptions = [
    { value: "", label: "— Default —" },
    ...fontNames.map((name) => ({ value: name, label: name })),
  ];

  const handlePreviewVoice = async () => {
    if (!params.voiceName) return;
    try {
      const blob = await voicesApi.preview({
        voice_name: params.voiceName,
        text: "Hello, this is a voice preview.",
      });
      const url = URL.createObjectURL(blob);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      setAudioUrl(url);
      setTimeout(() => {
        audioRef.current?.play();
      }, 50);
    } catch {
      // ignore preview error
    }
  };

  React.useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {t("create.params")}
          <HelpTip content="Configure video generation parameters" />
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {/* Language */}
        <Select
          label={t("create.language")}
          options={LANGUAGE_OPTIONS}
          value={params.language}
          onChange={(e) => set("language", e.target.value)}
        />

        {/* Source */}
        <Select
          label={t("create.videoSource")}
          options={SOURCE_OPTIONS}
          value={params.videoSource}
          onChange={(e) => set("videoSource", e.target.value)}
        />

        {/* Aspect */}
        <Select
          label={t("create.videoAspect")}
          options={ASPECT_OPTIONS}
          value={params.videoAspect}
          onChange={(e) => set("videoAspect", e.target.value as VideoParams["videoAspect"])}
        />

        {/* Clip duration */}
        <Slider
          label={t("create.clipDuration")}
          showValue
          min={3}
          max={15}
          step={1}
          value={params.clipDuration}
          onChange={(e) => set("clipDuration", Number(e.target.value))}
        />

        {/* Paragraph count */}
        <Select
          label={t("create.paragraphCount")}
          options={PARAGRAPH_OPTIONS}
          value={String(params.paragraphNumber)}
          onChange={(e) => set("paragraphNumber", Number(e.target.value))}
        />

        {/* Voice engine */}
        <Select
          label={t("create.voiceEngine")}
          options={VOICE_ENGINE_OPTIONS}
          value={params.voiceEngine}
          onChange={(e) => set("voiceEngine", e.target.value)}
        />

        {/* Voice name */}
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <div className="flex flex-col gap-1 w-full">
              <span className="flex items-center gap-1 text-xs font-medium text-text-muted">
                {t("create.voice")}
                <HelpTip content="Select a TTS voice for narration" />
              </span>
              <Select
                options={voicesLoading ? [{ value: "", label: t("common.loading") }] : voiceOptions}
                value={params.voiceName}
                onChange={(e) => set("voiceName", e.target.value)}
              />
            </div>
          </div>
          <Button
            variant="outline"
            size="icon-sm"
            onClick={handlePreviewVoice}
            disabled={!params.voiceName}
            title={t("create.voicePreview")}
          >
            <IconPlayerPlay size={14} />
          </Button>
        </div>
        {audioUrl && (
          <audio ref={audioRef} src={audioUrl} className="hidden" />
        )}

        {/* BGM Volume */}
        <Slider
          label={t("create.bgmVolume")}
          showValue
          min={0}
          max={100}
          step={1}
          value={Math.round(params.bgmVolume * 100)}
          onChange={(e) => set("bgmVolume", Number(e.target.value) / 100)}
        />

        {/* Subtitle font (shown when subtitleEnabled) */}
        {params.subtitleEnabled && (
          <div className="flex flex-col gap-1 w-full">
            <span className="flex items-center gap-1 text-xs font-medium text-text-muted">
              {t("create.subtitleFont")}
              <HelpTip content="Font used for subtitle rendering" />
            </span>
            <Select
              options={fontsLoading ? [{ value: "", label: t("common.loading") }] : fontOptions}
              value={params.subtitleFontName}
              onChange={(e) => set("subtitleFontName", e.target.value)}
            />
          </div>
        )}

        {/* Subtitle toggle */}
        <Switch
          label={t("create.subtitles")}
          checked={params.subtitleEnabled}
          onChange={(e) => set("subtitleEnabled", e.target.checked)}
        />
      </CardContent>
    </Card>
  );
}
