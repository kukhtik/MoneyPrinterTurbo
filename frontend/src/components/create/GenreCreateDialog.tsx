import * as React from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { IconX } from "@tabler/icons-react";
import { genresApi, type Genre } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface GenreCreateDialogProps {
  open: boolean;
  onClose: () => void;
  onCreated: (genre: Genre) => void;
}

export function GenreCreateDialog({ open, onClose, onCreated }: GenreCreateDialogProps) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [name, setName] = React.useState("");

  // Backend POST /genres requires {id, name} — derive id from name
  const mutation = useMutation({
    mutationFn: () =>
      genresApi.create({
        id: name.trim().toLowerCase().replace(/\s+/g, "_"),
        name: name.trim(),
      }),
    onSuccess: (res) => {
      // res is BackendEnvelope<Genre>; unwrap .data
      const genre = res.data;
      queryClient.invalidateQueries({ queryKey: ["genres"] });
      onCreated(genre);
      setName("");
      onClose();
    },
  });

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <div className="relative z-10 w-full max-w-sm rounded-xl border border-border bg-surface p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-text">{t("create.genreCreateTitle")}</h2>
          <button onClick={onClose} className="text-text-muted hover:text-text">
            <IconX size={18} />
          </button>
        </div>

        <div className="flex flex-col gap-4">
          <Input
            label={t("create.genre")}
            placeholder={t("create.genreNamePlaceholder")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && name.trim()) mutation.mutate();
            }}
          />

          {mutation.isError && (
            <p className="text-xs text-danger">
              {(mutation.error as Error).message}
            </p>
          )}

          <div className="flex justify-end gap-2">
            <Button variant="outline" size="sm" onClick={onClose}>
              {t("common.cancel")}
            </Button>
            <Button
              size="sm"
              onClick={() => mutation.mutate()}
              disabled={!name.trim() || mutation.isPending}
            >
              {mutation.isPending ? t("common.loading") : t("common.save")}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
