const VARIANTS = {
  pending:    "bg-surface-3   text-text-secondary border-surface-4",
  analyzing:  "bg-info/10     text-info           border-info/30",
  generating: "bg-accent/10   text-accent         border-accent/30",
  reviewing:  "bg-gold/10     text-gold           border-gold/30",
  exporting:  "bg-info/10     text-info           border-info/30",
  done:       "bg-success/10  text-success        border-success/30",
  failed:     "bg-danger/10   text-danger         border-danger/30",
  // Generic
  default:    "bg-surface-3   text-text-secondary border-surface-4",
  blue:       "bg-accent/10   text-accent         border-accent/30",
  green:      "bg-success/10  text-success        border-success/30",
  red:        "bg-danger/10   text-danger         border-danger/30",
  yellow:     "bg-warning/10  text-warning        border-warning/30",
  gold:       "bg-gold/10     text-gold           border-gold/30",
};

const DOTS = {
  analyzing:  "bg-info animate-pulse",
  generating: "bg-accent animate-pulse",
  reviewing:  "bg-gold animate-pulse",
  exporting:  "bg-info animate-pulse",
  done:       "bg-success",
  failed:     "bg-danger",
};

export function Badge({ label, variant = "default", dot = false, size = "sm" }) {
  const cls = VARIANTS[variant] || VARIANTS.default;
  const dotCls = DOTS[variant];
  const sizeClass = size === "xs" ? "text-xs px-1.5 py-0.5 gap-1" : "text-xs px-2 py-0.5 gap-1.5";

  return (
    <span className={`inline-flex items-center rounded-full border font-medium ${cls} ${sizeClass}`}>
      {dot && dotCls && (
        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotCls}`} />
      )}
      {label}
    </span>
  );
}
