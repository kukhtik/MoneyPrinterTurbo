import * as React from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  IconSparkles,
  IconPlayerPlay,
  IconMicrophone,
  IconLanguage,
  IconAlertCircle,
} from "@tabler/icons-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { scriptsApi, tasksApi, voicesApi, type TaskCreateParams } from "@/lib/api";

// TODO: Replace placeholder UI with full Create wizard (step-by-step flow):
//   Step 1 – Subject / topic input + Advisor suggestions
//   Step 2 – Script editor (generate / manual) + terms preview
//   Step 3 – Media: stock video search, music selection, subtitle config
//   Step 4 – Voice: engine, voice name, speed/pitch sliders
//   Step 5 – Advanced: resolution, FPS, watermark, translations
//   Step 6 – Review & generate → poll task progress w/ live log stream
//   Batch mode toggle → BatchCreateRequest modal
// See src/lib/api.ts for all available endpoints.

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

export default function Create() {
  const { t } = useTranslation();

  const [subject, setSubject] = React.useState("");
  const [script, setScript] = React.useState("");
  const [language, setLanguage] = React.useState("en");
  const [voiceName, setVoiceName] = React.useState("");

  // Fetch voices
  const { data: voices = [] } = useQuery({
    queryKey: ["voices"],
    queryFn: voicesApi.list,
    staleTime: 60_000,
  });

  const voiceOptions = [
    { value: "", label: "— Select voice —" },
    ...voices.map((v) => ({
      value: v.name,
      label: `${v.name} (${v.language}, ${v.gender})`,
    })),
  ];

  // Generate script mutation
  const generateScript = useMutation({
    mutationFn: () =>
      scriptsApi.generate({ subject, language, paragraphs: 3 }),
    onSuccess: (data) => setScript(data.script),
  });

  // Create task mutation
  const createTask = useMutation({
    mutationFn: (params: TaskCreateParams) => tasksApi.create(params),
    onSuccess: (task) => {
      // TODO: navigate to Library and open the task progress panel
      alert(`Task created: ${task.id}`);
    },
  });

  function handleGenerate() {
    const params: TaskCreateParams = {
      video_subject: subject,
      video_script: script || undefined,
      video_language: language,
      voice_name: voiceName || undefined,
    };
    createTask.mutate(params);
  }

  const canGenerate = subject.trim().length > 0 && !createTask.isPending;

  return (
    <div className="flex flex-col gap-6">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-text">{t("create.title")}</h1>
        <Badge variant="neutral">Alpha</Badge>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* ── Left column: inputs ── */}
        <div className="lg:col-span-2 flex flex-col gap-4">
          {/* Subject */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <IconSparkles size={16} className="text-accent" />
                {t("create.subjectLabel")}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Input
                placeholder={t("create.subjectPlaceholder")}
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
              />
            </CardContent>
          </Card>

          {/* Script */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span>{t("create.scriptLabel")}</span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => generateScript.mutate()}
                  disabled={!subject.trim() || generateScript.isPending}
                >
                  <IconSparkles size={14} />
                  {generateScript.isPending
                    ? t("common.loading")
                    : t("create.generateScript")}
                </Button>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {generateScript.isError && (
                <div className="mb-2 flex items-center gap-2 rounded border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
                  <IconAlertCircle size={14} />
                  {t("common.error")}:{" "}
                  {(generateScript.error as Error).message}
                </div>
              )}
              <Textarea
                placeholder={t("create.scriptPlaceholder")}
                value={script}
                onChange={(e) => setScript(e.target.value)}
                className="min-h-[200px]"
              />
            </CardContent>
          </Card>
        </div>

        {/* ── Right column: settings ── */}
        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <IconLanguage size={16} className="text-accent" />
                {t("create.languageLabel")}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Select
                options={LANGUAGE_OPTIONS}
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <IconMicrophone size={16} className="text-accent" />
                {t("create.voiceLabel")}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Select
                options={voiceOptions}
                value={voiceName}
                onChange={(e) => setVoiceName(e.target.value)}
              />
              {/* TODO: Add voice preview button using voicesApi.preview */}
            </CardContent>
          </Card>

          {/* Generate button */}
          <Button
            size="lg"
            onClick={handleGenerate}
            disabled={!canGenerate}
            className="w-full"
          >
            <IconPlayerPlay size={18} />
            {createTask.isPending
              ? t("common.loading")
              : t("create.generateVideo")}
          </Button>

          {createTask.isError && (
            <div className="flex items-center gap-2 rounded border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
              <IconAlertCircle size={14} />
              {(createTask.error as Error).message}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
