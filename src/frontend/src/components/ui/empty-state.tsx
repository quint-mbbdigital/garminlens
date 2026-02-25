import { cn } from "@/lib/utils";

interface EmptyStateProps {
  icon?: string;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({ icon, title, description, action, className }: EmptyStateProps) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 py-8 text-center", className)}>
      {icon && (
        <span className="text-2xl opacity-40" aria-hidden="true">{icon}</span>
      )}
      <p className="text-xs font-medium text-text-secondary">{title}</p>
      {description && (
        <p className="text-2xs text-text-muted max-w-[16rem] leading-snug">{description}</p>
      )}
      {action && <div className="mt-1">{action}</div>}
    </div>
  );
}
