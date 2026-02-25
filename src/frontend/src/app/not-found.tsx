import Link from "next/link";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-3 p-8">
      <div className="text-center">
        <div className="text-5xl font-bold tabular-nums text-text-muted mb-3">404</div>
        <div className="text-lg font-semibold text-text-primary mb-1">Page not found</div>
        <p className="text-sm text-text-secondary mb-6">
          That activity or page doesn&apos;t exist in GarminLens.
        </p>
        <Link
          href="/dashboard"
          className="text-sm px-4 py-2 rounded border border-accent text-accent hover:bg-accent/10 transition-colors"
        >
          &larr; Back to Dashboard
        </Link>
      </div>
    </div>
  );
}
