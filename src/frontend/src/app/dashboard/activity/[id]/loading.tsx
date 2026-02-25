export default function ActivityLoading() {
  return (
    <div className="min-h-screen bg-background p-4 animate-pulse">
      {/* Header skeleton */}
      <div className="mb-6 flex items-start justify-between">
        <div className="flex flex-col gap-2">
          <div className="h-3 w-20 rounded bg-surface-elevated" />
          <div className="h-5 w-40 rounded bg-surface-elevated" />
          <div className="h-3 w-52 rounded bg-surface-elevated" />
        </div>
        <div className="text-right flex flex-col gap-1 items-end">
          <div className="h-8 w-16 rounded bg-surface-elevated" />
          <div className="h-3 w-10 rounded bg-surface-elevated" />
          <div className="h-4 w-20 rounded bg-surface-elevated" />
        </div>
      </div>

      {/* Set chips skeleton */}
      <div className="rounded border border-border p-4 mb-4">
        <div className="h-4 w-12 rounded bg-surface-elevated mb-3" />
        <div className="flex gap-2 flex-wrap">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-7 w-20 rounded bg-surface-elevated" />
          ))}
        </div>
      </div>

      {/* Charts skeleton */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded border border-border p-4">
          <div className="h-4 w-28 rounded bg-surface-elevated mb-4" />
          <div className="h-44 w-full rounded bg-surface-elevated" />
        </div>
        <div className="rounded border border-border p-4">
          <div className="h-4 w-36 rounded bg-surface-elevated mb-4" />
          <div className="h-44 w-full rounded bg-surface-elevated" />
        </div>
      </div>

      {/* Lengths table skeleton */}
      <div className="rounded border border-border p-4 mt-4">
        <div className="h-4 w-24 rounded bg-surface-elevated mb-4" />
        <div className="flex flex-col gap-2">
          <div className="h-7 w-full rounded bg-surface-elevated" />
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-6 w-full rounded bg-surface-elevated/60" />
          ))}
        </div>
      </div>
    </div>
  );
}
