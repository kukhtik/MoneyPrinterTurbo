import { useQuery } from "@tanstack/react-query";
import { IconPlus } from "@tabler/icons-react";
import { useTranslation } from "react-i18next";
import { genresApi, type Genre } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface GenreBarProps {
  selectedId: string | null;
  onSelect: (genre: Genre | null) => void;
  onCreateClick: () => void;
}

export function GenreBar({ selectedId, onSelect, onCreateClick }: GenreBarProps) {
  const { t } = useTranslation();

  // GET /api/v1/genres returns BackendEnvelope<Genre[]>; unwrap .data
  const { data: genresEnvelope, isLoading, isError } = useQuery({
    queryKey: ["genres"],
    queryFn: genresApi.list,
    staleTime: 60_000,
  });

  const genres: Genre[] = genresEnvelope?.data ?? [];

  return (
    <div className="flex items-center gap-2">
      <div className="flex flex-1 items-center gap-2 overflow-x-auto pb-1">
        {isLoading && (
          <>
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-7 w-20 animate-pulse rounded-full bg-surface"
              />
            ))}
          </>
        )}
        {isError && (
          <span className="text-xs text-danger">{t("common.error")}</span>
        )}
        {genres.map((genre) => {
          const isSelected = genre.id === selectedId;
          return (
            <button
              key={genre.id}
              onClick={() => onSelect(isSelected ? null : genre)}
              className={cn(
                "shrink-0 rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                isSelected
                  ? "border-accent bg-accent text-accent-foreground"
                  : "border-border bg-surface text-text hover:border-accent hover:text-accent",
              )}
            >
              {genre.name}
            </button>
          );
        })}
      </div>
      <Button
        variant="outline"
        size="sm"
        onClick={onCreateClick}
        className="shrink-0"
      >
        <IconPlus size={14} />
        {t("create.addGenre")}
      </Button>
    </div>
  );
}
