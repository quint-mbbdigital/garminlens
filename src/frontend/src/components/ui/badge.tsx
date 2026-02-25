import { cn } from "@/lib/utils";

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  color?: string;
}

export function Badge({ className, color, children, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded px-2 py-px text-xs font-medium relative overflow-hidden",
        className,
      )}
      style={color ? { color } : undefined}
      {...props}
    >
      {color && (
        <span
          aria-hidden="true"
          className="absolute inset-0 rounded"
          style={{ backgroundColor: color, opacity: 0.13 }}
        />
      )}
      <span className="relative">{children}</span>
    </span>
  );
}
