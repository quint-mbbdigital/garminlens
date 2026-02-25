"use client";
import { useEffect, useCallback } from "react";
import { Command } from "cmdk";
import { useRouter } from "next/navigation";
import type { Activity, MetricCatalogEntry, UITokens } from "@/lib/types";
import { useUIStore } from "@/lib/store";
import { formatDistance } from "@/lib/utils";
import { Kbd } from "@/components/ui/kbd";

interface Props {
  activities: Activity[];
  activityTypeTokens?: UITokens["activityTypeTokens"];
  metricCatalog?: MetricCatalogEntry[];
}

function PaletteGroupHeading({ children }: { children: React.ReactNode }) {
  return (
    <span className="px-2 py-1 text-2xs text-text-muted uppercase tracking-wider">{children}</span>
  );
}

export function CommandPalette({ activities, activityTypeTokens = {}, metricCatalog = [] }: Props) {
  const { paletteOpen, openPalette, closePalette } = useUIStore();
  const router = useRouter();

  // Cmd+K / Ctrl+K toggle
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        paletteOpen ? closePalette() : openPalette();
      }
      if (e.key === "Escape") closePalette();
    },
    [paletteOpen, openPalette, closePalette]
  );

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  if (!paletteOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/60"
      onClick={closePalette}
    >
      <div
        className="w-full max-w-lg rounded-xl border border-border bg-surface shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <Command className="flex flex-col">
          <div className="border-b border-border px-4 py-3">
            <Command.Input
              autoFocus
              placeholder="Search activities by date, distance, type…"
              className="w-full bg-transparent text-sm text-text-primary placeholder-text-muted outline-none"
            />
          </div>
          <Command.List className="max-h-80 overflow-y-auto p-2">
            <Command.Empty className="py-4 text-center text-xs text-text-muted">
              No results
            </Command.Empty>

            <Command.Group heading={<PaletteGroupHeading>Navigate</PaletteGroupHeading>}>
              <Command.Item
                onSelect={() => { router.push("/dashboard"); closePalette(); }}
                className="flex items-center gap-2 rounded px-2 py-2 text-sm cursor-pointer hover:bg-surface-elevated aria-selected:bg-surface-elevated focus-visible:outline-none"
              >
                <span>Dashboard</span>
              </Command.Item>
            </Command.Group>

            <Command.Group heading={<PaletteGroupHeading>Activities</PaletteGroupHeading>}>
              {activities.map((a) => {
                // Build a comprehensive search value: type, date, distance, duration.
                // cmdk uses this string for its built-in fuzzy filter on Command.Input.
                const dateStr = a.startTs?.slice(0, 10) ?? "";
                const distM = Math.round(a.distanceM ?? 0);
                const durMin = Math.floor((a.durationSeconds ?? 0) / 60);
                const searchValue = `${a.activityType} ${dateStr} ${distM}m ${durMin}min`;
                const typeToken = activityTypeTokens[a.activityType];

                return (
                  <Command.Item
                    key={a.activityId}
                    value={searchValue}
                    onSelect={() => {
                      router.push(`/dashboard/activity/${a.activityId}`);
                      closePalette();
                    }}
                    className="flex items-center justify-between rounded px-2 py-2 text-sm cursor-pointer hover:bg-surface-elevated aria-selected:bg-surface-elevated focus-visible:outline-none"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {typeToken && (
                        <span aria-hidden="true" className="text-xs flex-shrink-0">{typeToken.icon}</span>
                      )}
                      <span className="text-text-muted text-xs flex-shrink-0">{dateStr}</span>
                      <span className="truncate">
                        {formatDistance(a.distanceM ?? 0)} {a.activityType}
                      </span>
                    </div>
                    <span className="text-text-muted text-xs">
                      {durMin}min
                    </span>
                  </Command.Item>
                );
              })}
            </Command.Group>

            {metricCatalog.length > 0 && (
              <Command.Group heading={<PaletteGroupHeading>Metrics</PaletteGroupHeading>}>
                {metricCatalog.map((m) => (
                  <Command.Item
                    key={m.metricId}
                    value={`metric ${m.metricId} ${m.displayName} ${m.unit} ${m.category}`}
                    onSelect={closePalette}
                    className="flex items-center justify-between rounded px-2 py-2 text-sm cursor-pointer hover:bg-surface-elevated aria-selected:bg-surface-elevated focus-visible:outline-none"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-mono text-2xs text-accent flex-shrink-0">{m.metricId}</span>
                      <span className="truncate text-text-secondary">{m.displayName}</span>
                    </div>
                    <span className="text-2xs text-text-muted flex-shrink-0 ml-2">
                      {m.unit} · {m.category}
                    </span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
          </Command.List>

          {/* Phase 4a: enriched shortcut grid footer */}
          <div className="border-t border-border px-3 py-2 grid grid-cols-3 gap-x-4 gap-y-1 text-2xs text-text-muted">
            <span className="flex items-center gap-1"><Kbd>↑</Kbd><Kbd>↓</Kbd> navigate</span>
            <span className="flex items-center gap-1"><Kbd>↵</Kbd> select</span>
            <span className="flex items-center gap-1"><Kbd>Esc</Kbd> close</span>
            <span className="flex items-center gap-1"><Kbd>J</Kbd><Kbd>K</Kbd> sessions</span>
            <span className="flex items-center gap-1"><Kbd>D</Kbd> compare</span>
            <span className="flex items-center gap-1"><Kbd>⌘U</Kbd> units</span>
          </div>
        </Command>
      </div>
    </div>
  );
}
