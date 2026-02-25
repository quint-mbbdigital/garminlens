"use client";
import * as RadixTooltip from "@radix-ui/react-tooltip";
import { cn } from "@/lib/utils";

interface AppTooltipProps {
  content: React.ReactNode;
  children: React.ReactNode;
  side?: "top" | "bottom" | "left" | "right";
  className?: string;
}

/**
 * Instrument-panel tooltip with consistent dark styling.
 * Wraps RadixTooltip with Provider — no need for a separate Provider in parent.
 * Uses openDelay=300, keyboard-focus accessible (Radix opens on focus by default).
 * z-index 60 — above Sheet (z-50) so tooltips in drawer are not clipped.
 */
export function AppTooltip({ content, children, side = "top", className }: AppTooltipProps) {
  return (
    <RadixTooltip.Provider delayDuration={300}>
      <RadixTooltip.Root>
        <RadixTooltip.Trigger asChild>{children}</RadixTooltip.Trigger>
        <RadixTooltip.Portal>
          <RadixTooltip.Content
            side={side}
            sideOffset={6}
            className={cn(
              "z-[60] max-w-[14rem] rounded px-2.5 py-1.5 text-[10px] leading-snug",
              className,
            )}
            style={{
              background: "hsl(var(--tooltip-bg))",
              border: "1px solid hsl(var(--tooltip-border))",
              color: "hsl(var(--text-primary))",
            }}
          >
            {content}
            <RadixTooltip.Arrow style={{ fill: "hsl(var(--tooltip-border))" }} />
          </RadixTooltip.Content>
        </RadixTooltip.Portal>
      </RadixTooltip.Root>
    </RadixTooltip.Provider>
  );
}
