"use client";

export function PrintButton() {
  return (
    <button
      onClick={() => window.print()}
      className="text-xs border border-accent text-accent rounded px-3 py-1 hover:bg-accent/10 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
    >
      Print / Export PDF
    </button>
  );
}
