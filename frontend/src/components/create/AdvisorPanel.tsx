import * as React from "react";
import { useMutation } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { IconSend, IconLoader2 } from "@tabler/icons-react";
import { advisorApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

interface AdvisorPanelProps {
  subject: string;
  language: string;
  terms: string[];
}

export function AdvisorPanel({ subject, language, terms }: AdvisorPanelProps) {
  const { t } = useTranslation();
  const [chatHistory, setChatHistory] = React.useState<ChatMessage[]>([]);
  const [question, setQuestion] = React.useState("");
  const chatRef = React.useRef<HTMLDivElement>(null);

  // Build the context object that the backend advisor expects as {context: dict, question?: str}
  function buildContext(): Record<string, unknown> {
    return {
      subject,
      language,
      terms,
    };
  }

  // Initial advice — POST /api/v1/advisor with context only, no question
  const adviseMutation = useMutation({
    mutationFn: () => advisorApi.advise(buildContext()),
  });

  // Chat — POST /api/v1/advisor with same context + question
  // There is no /advisor/chat endpoint; the single POST endpoint handles both.
  const chatMutation = useMutation({
    mutationFn: (q: string) => advisorApi.advise(buildContext(), q),
    onSuccess: (res) => {
      const data = res.data;
      // Render suggestions as the assistant reply; append any warnings too
      const parts: string[] = [];
      if (data.suggestions?.length) parts.push(...data.suggestions);
      if (data.warnings?.length) parts.push(...data.warnings.map((w) => `⚠ ${w}`));
      setChatHistory((prev) => [
        ...prev,
        { role: "assistant", content: parts.join("\n") || "No suggestions." },
      ]);
    },
  });

  const handleSend = () => {
    const trimmed = question.trim();
    if (!trimmed) return;
    setChatHistory((prev) => [...prev, { role: "user", content: trimmed }]);
    setQuestion("");
    chatMutation.mutate(trimmed);
  };

  React.useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [chatHistory]);

  const adviseData = adviseMutation.data?.data;

  return (
    <div className="flex flex-col gap-4">
      {/* Get initial advice */}
      <div className="flex flex-col gap-3">
        <Button
          variant="outline"
          size="sm"
          onClick={() => adviseMutation.mutate()}
          disabled={!subject.trim() || adviseMutation.isPending}
          className="w-fit"
        >
          {adviseMutation.isPending ? (
            <IconLoader2 size={14} className="animate-spin" />
          ) : null}
          {t("create.advisorGet")}
        </Button>

        {adviseMutation.isError && (
          <p className="text-xs text-danger">
            {(adviseMutation.error as Error).message}
          </p>
        )}

        {adviseData && (
          <div className="flex flex-col gap-3">
            {adviseData.suggestions.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-text-muted">Suggestions</span>
                <ul className="flex flex-col gap-1">
                  {adviseData.suggestions.map((s, i) => (
                    <li key={i} className="text-xs text-text">
                      {s}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {adviseData.warnings.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {adviseData.warnings.map((warning, i) => (
                  <Badge key={i} variant="outline">
                    {warning}
                  </Badge>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Chat — reuses POST /api/v1/advisor with question */}
      <div className="flex flex-col gap-2 border-t border-border pt-3">
        <div
          ref={chatRef}
          className="flex max-h-64 min-h-[80px] flex-col gap-2 overflow-y-auto"
        >
          {chatHistory.length === 0 && (
            <p className="text-xs text-text-muted">{t("create.advisorPlaceholder")}</p>
          )}
          {chatHistory.map((msg, i) => (
            <div
              key={i}
              className={
                msg.role === "user"
                  ? "self-end rounded-lg bg-accent px-3 py-1.5 text-xs text-accent-foreground"
                  : "self-start rounded-lg bg-surface px-3 py-1.5 text-xs text-text"
              }
            >
              {msg.content}
            </div>
          ))}
          {chatMutation.isPending && (
            <div className="self-start rounded-lg bg-surface px-3 py-1.5 text-xs text-text-muted">
              <IconLoader2 size={12} className="inline animate-spin" />
            </div>
          )}
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            placeholder={t("create.advisorPlaceholder")}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            className="flex-1 rounded border border-border bg-background px-3 py-1.5 text-xs text-text placeholder:text-text-muted focus:border-accent focus:outline-none"
          />
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={handleSend}
            disabled={!question.trim() || chatMutation.isPending}
          >
            <IconSend size={14} />
          </Button>
        </div>
        {chatMutation.isError && (
          <p className="text-xs text-danger">
            {(chatMutation.error as Error).message}
          </p>
        )}
      </div>
    </div>
  );
}
