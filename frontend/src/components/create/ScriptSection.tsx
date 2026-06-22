import * as React from "react";
import { useMutation } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { IconSparkles, IconX, IconPlus } from "@tabler/icons-react";
import { scriptsApi, termsApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { HelpTip } from "./HelpTip";

interface ScriptSectionProps {
  subject: string;
  language: string;
  script: string;
  onScriptChange: (s: string) => void;
  terms: string[];
  onTermsChange: (t: string[]) => void;
}

export function ScriptSection({
  subject,
  language,
  script,
  onScriptChange,
  terms,
  onTermsChange,
}: ScriptSectionProps) {
  const { t } = useTranslation();
  const [newTerm, setNewTerm] = React.useState("");

  const scriptMutation = useMutation({
    mutationFn: () =>
      scriptsApi.generate({ subject, language, paragraphs: 3 }),
    onSuccess: async (data) => {
      onScriptChange(data.script);
      termsMutation.mutate(data.script);
    },
  });

  const termsMutation = useMutation({
    mutationFn: (s: string) => termsApi.extract({ script: s, amount: 10 }),
    onSuccess: (data) => onTermsChange(data.terms),
  });

  const handleGenerate = () => {
    if (!subject.trim()) return;
    scriptMutation.mutate();
  };

  const removeTerm = (term: string) => {
    onTermsChange(terms.filter((s) => s !== term));
  };

  const addTerm = () => {
    const trimmed = newTerm.trim();
    if (trimmed && !terms.includes(trimmed)) {
      onTermsChange([...terms, trimmed]);
      setNewTerm("");
    }
  };

  const isPending = scriptMutation.isPending || termsMutation.isPending;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          <span className="flex items-center gap-2">
            {t("create.script")}
            <HelpTip content={t("create.scriptPlaceholderFull")} />
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={handleGenerate}
            disabled={!subject.trim() || isPending}
          >
            <IconSparkles size={14} />
            {isPending ? t("create.scriptGenerating") : t("create.scriptAndTerms")}
          </Button>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {scriptMutation.isError && (
          <p className="text-xs text-danger">
            {(scriptMutation.error as Error).message}
          </p>
        )}
        <Textarea
          placeholder={t("create.scriptPlaceholderFull")}
          value={script}
          onChange={(e) => onScriptChange(e.target.value)}
          className="min-h-[220px]"
        />

        {/* Terms */}
        <div className="flex flex-col gap-2">
          <span className="text-xs font-medium text-text-muted">{t("create.terms")}</span>
          <div className="flex flex-wrap gap-1.5">
            {terms.map((term) => (
              <span
                key={term}
                className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-0.5 text-xs text-text"
              >
                {term}
                <button
                  onClick={() => removeTerm(term)}
                  className="text-text-muted hover:text-danger"
                >
                  <IconX size={10} />
                </button>
              </span>
            ))}
            <div className="flex items-center gap-1">
              <input
                type="text"
                placeholder={t("create.addTerm")}
                value={newTerm}
                onChange={(e) => setNewTerm(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addTerm()}
                className="h-6 rounded-full border border-border bg-background px-2 text-xs text-text placeholder:text-text-muted focus:border-accent focus:outline-none"
              />
              <button
                onClick={addTerm}
                disabled={!newTerm.trim()}
                className="text-text-muted hover:text-accent disabled:opacity-40"
              >
                <IconPlus size={14} />
              </button>
            </div>
          </div>
          {termsMutation.isError && (
            <p className="text-xs text-warning">
              {(termsMutation.error as Error).message}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
