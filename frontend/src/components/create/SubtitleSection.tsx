import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { fontsApi } from "@/lib/api";
import { Switch } from "@/components/ui/switch";
import { Select } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { HelpTip } from "./HelpTip";

interface SubtitleSectionProps {
  enabled: boolean;
  onEnabledChange: (v: boolean) => void;
  fontName: string;
  onFontChange: (f: string) => void;
  fontSize: number;
  onFontSizeChange: (n: number) => void;
  color: string;
  onColorChange: (c: string) => void;
}

export function SubtitleSection({
  enabled,
  onEnabledChange,
  fontName,
  onFontChange,
  fontSize,
  onFontSizeChange,
  color,
  onColorChange,
}: SubtitleSectionProps) {
  const { t } = useTranslation();

  // GET /api/v1/fonts returns BackendEnvelope<{fonts: string[]}>; unwrap
  const { data: fontsEnvelope, isLoading } = useQuery({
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

  const fontOptions = [
    { value: "", label: "— Default —" },
    ...fontNames.map((name) => ({ value: name, label: name })),
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {t("create.subtitles")}
          <HelpTip content="Configure subtitle appearance" />
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Switch
          label={t("create.subtitles")}
          checked={enabled}
          onChange={(e) => onEnabledChange(e.target.checked)}
        />

        {enabled && (
          <>
            <Select
              label={t("create.subtitleFont")}
              options={isLoading ? [{ value: "", label: t("common.loading") }] : fontOptions}
              value={fontName}
              onChange={(e) => onFontChange(e.target.value)}
            />

            <Slider
              label={t("create.subtitleFontSize")}
              showValue
              min={20}
              max={80}
              step={1}
              value={fontSize}
              onChange={(e) => onFontSizeChange(Number(e.target.value))}
            />

            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium text-text-muted">
                {t("create.subtitleColor")}
              </label>
              <input
                type="color"
                value={color}
                onChange={(e) => onColorChange(e.target.value)}
                className="h-8 w-16 cursor-pointer rounded border border-border bg-transparent"
              />
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
