import { cn } from "@/lib/utils";

export function Kbd({ className, children, ...props }: React.HTMLAttributes<HTMLElement>) {
  return (
    <kbd
      className={cn(
        "font-mono px-1 rounded border border-border bg-surface-elevated",
        "text-text-secondary text-2xs leading-none inline-flex items-center",
        className,
      )}
      {...props}
    >
      {children}
    </kbd>
  );
}
