import { Loader2 } from "lucide-react";

const VARIANTS = {
  primary:  "bg-accent hover:bg-accent-hover text-white shadow-glow hover:shadow-glow disabled:shadow-none",
  secondary:"bg-surface-3 hover:bg-surface-4 text-text-primary border border-surface-4",
  ghost:    "hover:bg-surface-3 text-text-secondary hover:text-text-primary",
  danger:   "bg-danger/10 hover:bg-danger/20 text-danger border border-danger/30",
  gold:     "bg-gold/10 hover:bg-gold/20 text-gold border border-gold/30 shadow-glow-gold",
  outline:  "border border-accent/40 hover:border-accent text-accent hover:bg-accent/10",
};

const SIZES = {
  xs: "px-2.5 py-1 text-xs gap-1.5",
  sm: "px-3 py-1.5 text-sm gap-2",
  md: "px-4 py-2 text-sm gap-2",
  lg: "px-5 py-2.5 text-base gap-2.5",
};

export function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  icon: Icon,
  iconRight: IconRight,
  className = "",
  disabled,
  ...props
}) {
  return (
    <button
      disabled={disabled || loading}
      className={`
        inline-flex items-center justify-center font-medium rounded-lg
        transition-all duration-150 cursor-pointer
        disabled:opacity-50 disabled:cursor-not-allowed
        ${VARIANTS[variant]}
        ${SIZES[size]}
        ${className}
      `}
      {...props}
    >
      {loading
        ? <Loader2 size={size === "lg" ? 18 : 15} className="animate-spin shrink-0" />
        : Icon && <Icon size={size === "lg" ? 18 : 15} className="shrink-0" />
      }
      {children}
      {!loading && IconRight && (
        <IconRight size={size === "lg" ? 18 : 15} className="shrink-0" />
      )}
    </button>
  );
}
