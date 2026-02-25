"use client";

import { useEffect } from "react";
import Link from "next/link";

interface Props {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function ActivityError({ error, reset }: Props) {
  useEffect(() => {
    console.error("[Activity error]", error);
  }, [error]);

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-4 p-8">
      <div className="text-center max-w-sm">
        <div className="text-xl font-bold text-error mb-2">Activity unavailable</div>
        <p className="text-sm text-text-secondary mb-1">
          Could not load this activity from the backend.
        </p>
        <p className="text-xs text-text-muted font-mono mb-6">{error.message}</p>
        <div className="flex gap-3 justify-center">
          <button
            onClick={reset}
            className="text-sm px-4 py-2 rounded border border-accent text-accent hover:bg-accent/10 transition-colors"
          >
            Retry
          </button>
          <Link
            href="/dashboard"
            className="text-sm px-4 py-2 rounded border border-border text-text-secondary hover:bg-surface-elevated transition-colors"
          >
            &larr; Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
