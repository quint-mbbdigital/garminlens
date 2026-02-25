"use client";

import { useEffect } from "react";

interface Props {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function DashboardError({ error, reset }: Props) {
  useEffect(() => {
    console.error("[Dashboard error]", error);
  }, [error]);

  return (
    <div className="flex h-screen flex-col items-center justify-center gap-4 bg-background p-8">
      <div className="text-center max-w-md">
        <div className="text-2xl font-bold text-error mb-2">Dashboard unavailable</div>
        <p className="text-sm text-text-secondary mb-1">
          Could not connect to the GarminLens backend. Make sure the API server is running.
        </p>
        <p className="text-xs text-text-muted font-mono mb-6">
          {error.message}
        </p>
        <div className="flex gap-3 justify-center">
          <button
            onClick={reset}
            className="text-sm px-4 py-2 rounded border border-accent text-accent hover:bg-accent/10 transition-colors"
          >
            Retry
          </button>
          <a
            href="http://127.0.0.1:8000/health"
            target="_blank"
            rel="noreferrer"
            className="text-sm px-4 py-2 rounded border border-border text-text-secondary hover:bg-surface-elevated transition-colors"
          >
            Check API health
          </a>
        </div>
        <p className="mt-6 text-xs text-text-muted">
          Start the backend:{" "}
          <code className="bg-surface rounded px-1">
            cd src/backend &amp;&amp; .venv/bin/python -m garminlens.main
          </code>
        </p>
      </div>
    </div>
  );
}
