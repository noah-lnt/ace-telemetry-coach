import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-widest",
  {
    variants: {
      variant: {
        default: "bg-accent text-bg",
        secondary: "bg-elevated text-text border border-border",
        outline: "border border-border text-muted",
        success: "bg-green/15 text-green border border-green/30",
        warning: "bg-orange/15 text-orange border border-orange/30",
        danger: "bg-red/15 text-red border border-red/30",
        live: "bg-green/20 text-green border border-green/40",
        muted: "bg-surface text-muted border border-border",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
