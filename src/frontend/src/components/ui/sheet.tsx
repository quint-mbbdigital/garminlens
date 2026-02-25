"use client";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

export interface SheetProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  children?: React.ReactNode;
}

/**
 * Right-side slide-in sheet built on Radix Dialog.
 *
 * Closes on Escape and overlay click (Radix default behavior).
 * CSS keyframe animations are defined in globals.css — no re-injection on mount.
 */
export function Sheet({ open, onOpenChange, children }: SheetProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        {/* Overlay */}
        <Dialog.Overlay
          data-sheet-overlay
          className="fixed inset-0 z-40"
          style={{ backgroundColor: "rgba(0,0,0,0.4)" }}
        />

        {/* Sheet content */}
        <Dialog.Content
          data-sheet-content
          className={cn(
            "fixed right-0 top-0 z-50 h-screen overflow-y-auto",
            "w-[min(90vw,900px)]",
            "bg-background border-l border-border shadow-2xl",
            "focus:outline-none",
          )}
        >
          {/* Visually hidden title satisfies Radix Dialog a11y requirement */}
          <Dialog.Title className="sr-only">Activity detail</Dialog.Title>

          {/* Close button */}
          <Dialog.Close
            className="absolute right-3 top-3 z-10 rounded border border-border bg-surface p-1 text-text-muted hover:bg-surface-elevated hover:text-text-secondary transition-colors flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
            aria-label="Close"
          >
            <X size={14} aria-hidden="true" />
          </Dialog.Close>

          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
