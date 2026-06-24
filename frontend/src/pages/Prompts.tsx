import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { promptsApi, type PromptEntry, type Genre } from "@/lib/api";
import { GenreBar } from "@/components/create/GenreBar";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";

// One-line description of what each pipeline step does.
const STEP_DESC: Record<string, string> = {
  script: "Базовый сценарий ролика",
  long_form: "История-нарратив: хук → история → развязка",
  documentary: "Документальный сценарий строго по источнику (Wikipedia)",
  terms: "Поисковые слова для стоковых видео",
  storyboard: "Раскадровка: сцены + движение камеры",
  review: "Факт-чек и арт-дирекшн раскадровки",
  metadata: "Заголовок / описание / хэштеги для публикации",
  topics: "Идеи кликабельных заголовков для ниши",
  translate: "Перевод нарратива на другой язык",
  advisor: "AI-советник по контенту",
  image: "Промпт генерации картинки сцены",
  motion: "Промпт движения камеры (image-to-video)",
  music: "Промпт фоновой музыки",
};

// Sensible sample values so "▶ Прогнать" works in one click.
const SAMPLE: Record<string, string> = {
  video_subject: "The forgotten engineer who saved a city",
  title: "The forgotten engineer who saved a city",
  language: "English",
  paragraph_number: "1",
  count: "5",
  amount: "5",
  scene_count: "6",
  video_script:
    "In 1952 a young engineer noticed a hairline crack everyone else ignored. He had three days to prove it would bring down the dam.",
  style_prompt: "cinematic parable, warm amber palette, painterly, 9:16",
  style_hint: "cinematic parable, warm amber palette, painterly, 9:16",
  source_text:
    "The Tunguska event was a roughly 12-megaton explosion that flattened 2,150 square kilometres of Siberian forest near the Podkamennaya Tunguska River on 30 June 1908. No crater was ever found.",
  scenes_json:
    '[{"image_prompt":"a vast Siberian forest flattened at dawn","motion_prompt":"slow push-in, mist drifting"}]',
  niche: "world history and forgotten events",
  platform: "youtube_shorts",
  title_max: "100",
  caption_max: "2000",
  hashtag_count: "3",
  language_instruction: "Write everything in English.",
  scene_index: "2",
  scene_description: "a lone figure walking through ruins at dusk",
  image_prompt: "a desert caravan at dusk, warm torchlight, painterly",
  mood: "tense, cinematic, slowly building",
  target_language: "Spanish",
  text: "In 1952 a young engineer noticed a hairline crack everyone else ignored.",
  context_json: "{}",
  question: "How do I make my hook stronger?",
};

interface PreviewState {
  loading: boolean;
  output?: string;
  sentPrompt?: string;
  error?: string;
}

export default function Prompts() {
  const qc = useQueryClient();
  const navigate = useNavigate();

  // Which template (genre) we're editing — null = global defaults.
  const [genre, setGenre] = React.useState<Genre | null>(null);
  const genreId = genre?.id;

  const { data, isLoading } = useQuery({
    queryKey: ["prompts", genreId ?? "_global"],
    queryFn: () => promptsApi.list(genreId),
  });
  const entries = data?.data ?? {};

  // local state, reset whenever the active template changes
  const [edits, setEdits] = React.useState<Record<string, string>>({});
  const [vars, setVars] = React.useState<Record<string, Record<string, string>>>({});
  const [previews, setPreviews] = React.useState<Record<string, PreviewState>>({});
  const [filter, setFilter] = React.useState("");

  const selectGenre = (g: Genre | null) => {
    setGenre(g);
    setEdits({});
    setPreviews({});
  };

  const saveMutation = useMutation({
    mutationFn: (overrides: Record<string, { template?: string }>) =>
      promptsApi.put(overrides, genreId),
    onSuccess: () => {
      setEdits({});
      qc.invalidateQueries({ queryKey: ["prompts"] });
    },
  });

  const templateOf = (step: string, e: PromptEntry) => edits[step] ?? e.template ?? "";
  const varValue = (step: string, v: string) => vars[step]?.[v] ?? SAMPLE[v] ?? "";
  const setVar = (step: string, v: string, val: string) =>
    setVars((p) => ({ ...p, [step]: { ...(p[step] ?? {}), [v]: val } }));

  const runPreview = async (step: string, e: PromptEntry) => {
    const declared = e.variables ?? [];
    const filled: Record<string, string> = {};
    declared.forEach((v) => (filled[v] = varValue(step, v)));
    setPreviews((p) => ({ ...p, [step]: { loading: true } }));
    try {
      // Persist a pending edit first so the preview uses the edited template.
      if (edits[step] !== undefined && edits[step] !== e.template) {
        await promptsApi.put({ [step]: { template: edits[step] } }, genreId);
        qc.invalidateQueries({ queryKey: ["prompts"] });
      }
      const res = await promptsApi.preview(step, filled, genreId);
      setPreviews((p) => ({
        ...p,
        [step]: {
          loading: false,
          output: res.data?.output ?? "",
          sentPrompt: res.data?.prompt ?? "",
        },
      }));
    } catch (err) {
      setPreviews((p) => ({
        ...p,
        [step]: { loading: false, error: (err as Error).message || "Ошибка" },
      }));
    }
  };

  const dirtyCount = Object.keys(edits).filter((s) => edits[s] !== entries[s]?.template).length;

  const saveAll = () => {
    const overrides: Record<string, { template?: string }> = {};
    Object.keys(edits).forEach((s) => {
      if (edits[s] !== entries[s]?.template) overrides[s] = { template: edits[s] };
    });
    if (Object.keys(overrides).length) saveMutation.mutate(overrides);
  };

  const steps = Object.keys(entries).filter(
    (s) =>
      !filter ||
      s.toLowerCase().includes(filter.toLowerCase()) ||
      (STEP_DESC[s] ?? "").toLowerCase().includes(filter.toLowerCase()),
  );

  const isOverridden = (e: PromptEntry) =>
    genreId ? Boolean(e.genre_overridden) : Boolean(e.overridden);

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4">
      {/* Sticky header */}
      <div className="sticky top-0 z-10 -mx-1 flex flex-col gap-2 bg-background/85 px-1 py-2 backdrop-blur">
        <div className="flex items-center gap-3">
          <div className="flex-1">
            <h1 className="text-xl font-bold text-text">Промпты</h1>
            <p className="text-xs text-text-muted">
              {genreId ? (
                <>Шаблон: <span className="text-accent">{genre?.name}</span> — переопределяет глобальные для этого жанра</>
              ) : (
                <>Глобальные промпты — общие для всех жанров. Выбери шаблон ниже, чтобы задать свои.</>
              )}
            </p>
          </div>
          <input
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="фильтр…"
            className="h-9 w-28 rounded-md border border-border bg-surface px-3 text-sm text-text outline-none focus:border-accent"
          />
          <Button onClick={saveAll} disabled={!dirtyCount || saveMutation.isPending}>
            {saveMutation.isPending ? "Сохранение…" : `Сохранить${dirtyCount ? ` (${dirtyCount})` : ""}`}
          </Button>
        </div>

        {/* Template switcher — like Create's genre bar */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => selectGenre(null)}
            className={`shrink-0 rounded-full border px-3 py-1 text-sm font-medium transition-colors ${
              !genreId
                ? "border-accent bg-accent/15 text-accent"
                : "border-border text-text-muted hover:border-accent/50 hover:text-text"
            }`}
          >
            Глобальные
          </button>
          <div className="min-w-0 flex-1">
            <GenreBar
              selectedId={genreId ?? null}
              onSelect={selectGenre}
              onCreateClick={() => navigate("/settings")}
            />
          </div>
        </div>
      </div>

      {isLoading && <div className="py-10 text-center text-sm text-text-muted">Загрузка…</div>}

      <motion.div
        key={genreId ?? "_global"}
        className="flex flex-col gap-4"
        initial="hidden"
        animate="show"
        variants={{ show: { transition: { staggerChildren: 0.04 } } }}
      >
        {steps.map((step) => {
          const e = entries[step];
          const tmpl = templateOf(step, e);
          const declared = e.variables ?? [];
          const pv = previews[step];
          const isDirty = edits[step] !== undefined && edits[step] !== e.template;
          return (
            <motion.div
              key={step}
              variants={{ hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0 } }}
            >
              <Card className="overflow-hidden">
                <CardContent className="flex flex-col gap-3 p-4">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-accent">{step}</span>
                    <span className="text-xs text-text-muted">— {STEP_DESC[step] ?? e.name}</span>
                    <div className="ml-auto flex gap-1">
                      {isDirty && <Badge variant="warning">не сохранено</Badge>}
                      {isOverridden(e) && !isDirty && (
                        <Badge>{genreId ? "свой для жанра" : "изменён"}</Badge>
                      )}
                    </div>
                  </div>

                  <Textarea
                    value={tmpl}
                    onChange={(ev) => setEdits((p) => ({ ...p, [step]: ev.target.value }))}
                    rows={7}
                    className="font-mono text-xs leading-relaxed"
                    spellCheck={false}
                  />

                  {declared.length > 0 && (
                    <div className="flex flex-col gap-2 rounded-md border border-border/60 bg-background/40 p-3">
                      <div className="text-[11px] font-medium uppercase tracking-wide text-text-muted">
                        Переменные превью
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        {declared.map((v) => (
                          <label key={v} className="flex flex-col gap-1">
                            <span className="font-mono text-[11px] text-text-muted">{v}</span>
                            <input
                              value={varValue(step, v)}
                              onChange={(ev) => setVar(step, v, ev.target.value)}
                              className="h-8 rounded border border-border bg-surface px-2 text-xs text-text outline-none focus:border-accent"
                            />
                          </label>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="flex items-center gap-2">
                    <Button onClick={() => runPreview(step, e)} disabled={pv?.loading} className="gap-2">
                      {pv?.loading ? (
                        <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                      ) : (
                        "▶"
                      )}
                      Прогнать
                    </Button>
                    {isDirty && (
                      <button
                        onClick={() =>
                          setEdits((p) => {
                            const n = { ...p };
                            delete n[step];
                            return n;
                          })
                        }
                        className="text-xs text-text-muted transition-colors hover:text-text"
                      >
                        отменить правки
                      </button>
                    )}
                  </div>

                  <AnimatePresence initial={false}>
                    {pv && !pv.loading && (
                      <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: 0.25 }}
                        className="overflow-hidden"
                      >
                        {pv.error ? (
                          <div className="rounded-md border border-danger/40 bg-danger/10 p-3 text-xs text-danger">
                            {pv.error}
                            <div className="mt-1 text-text-muted">
                              Нужен поднятый туннель (Gemini) — превью делает живой LLM-вызов.
                            </div>
                          </div>
                        ) : (
                          <div className="rounded-md border border-success/30 bg-success/5 p-3">
                            <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-success">
                              Вывод LLM
                            </div>
                            <div className="whitespace-pre-wrap text-sm text-text">{pv.output}</div>
                          </div>
                        )}
                      </motion.div>
                    )}
                  </AnimatePresence>
                </CardContent>
              </Card>
            </motion.div>
          );
        })}
      </motion.div>
    </div>
  );
}
