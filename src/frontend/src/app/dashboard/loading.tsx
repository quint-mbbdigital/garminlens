export default function DashboardLoading() {
  return (
    <div className="flex h-screen flex-col overflow-hidden animate-pulse">
      {/* Top bar skeleton */}
      <header className="flex items-center justify-between border-b border-border px-4 py-2 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="h-3.5 w-24 rounded bg-surface-elevated" />
          <div className="h-3 w-20 rounded bg-surface-elevated" />
        </div>
        <div className="h-5 w-16 rounded bg-surface-elevated" />
      </header>

      {/* Streak bar skeleton */}
      <div className="bg-surface border-b border-border px-4 py-2 flex gap-4 flex-shrink-0">
        <div className="h-3 w-28 rounded bg-surface-elevated" />
        <div className="h-3 w-24 rounded bg-surface-elevated" />
      </div>

      {/* 3-lens grid skeleton */}
      <main className="flex-1 overflow-hidden grid grid-cols-[280px_1fr_280px] gap-0 divide-x divide-border">
        {/* Left panel */}
        <aside className="p-3 flex flex-col gap-2">
          <div className="h-3 w-16 rounded bg-surface-elevated mb-2" />
          {Array.from({ length: 7 }).map((_, i) => (
            <div key={i} className="rounded border border-border p-2 flex flex-col gap-1.5">
              <div className="flex justify-between">
                <div className="h-3 w-20 rounded bg-surface-elevated" />
                <div className="h-3 w-14 rounded bg-surface-elevated" />
              </div>
              <div className="h-1 w-full rounded-full bg-surface-elevated" />
            </div>
          ))}
        </aside>

        {/* Center panel */}
        <section className="p-3 flex flex-col gap-3">
          <div className="h-3 w-12 rounded bg-surface-elevated" />
          <div className="grid grid-cols-2 gap-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="rounded border border-border bg-surface p-2.5 flex flex-col gap-2">
                <div className="flex justify-between">
                  <div className="h-3 w-16 rounded bg-surface-elevated" />
                  <div className="h-3 w-10 rounded bg-surface-elevated" />
                </div>
                <div className="h-5 w-20 rounded bg-surface-elevated" />
                <div className="h-7 w-full rounded bg-surface-elevated" />
              </div>
            ))}
          </div>
          <div className="flex flex-col gap-1 mt-2">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-7 rounded bg-surface-elevated" />
            ))}
          </div>
        </section>

        {/* Right panel */}
        <aside className="p-3 flex flex-col gap-2">
          <div className="h-3 w-12 rounded bg-surface-elevated mb-2" />
          <div className="rounded border border-border bg-surface p-3 flex flex-col gap-2">
            <div className="h-3 w-full rounded bg-surface-elevated" />
            <div className="h-3 w-4/5 rounded bg-surface-elevated" />
            <div className="h-3 w-3/5 rounded bg-surface-elevated" />
          </div>
          <div className="rounded border border-border p-3 flex flex-col gap-2">
            <div className="flex justify-between">
              <div className="h-3 w-20 rounded bg-surface-elevated" />
              <div className="h-3 w-12 rounded bg-surface-elevated" />
            </div>
            <div className="h-3 w-full rounded bg-surface-elevated" />
            <div className="h-3 w-4/5 rounded bg-surface-elevated" />
          </div>
        </aside>
      </main>

      {/* Bottom footer skeleton */}
      <footer className="border-t border-border bg-surface px-4 py-2 flex-shrink-0 flex gap-2">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="h-6 w-20 rounded border border-border bg-surface-elevated flex-shrink-0" />
        ))}
      </footer>
    </div>
  );
}
