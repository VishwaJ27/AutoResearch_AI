export function ProgressBar({ value = 0, label, showValue = true, color = "accent", className = "" }) {
  const pct = Math.min(100, Math.max(0, value));
  const barColor = {
    accent:  "bg-accent",
    success: "bg-success",
    warning: "bg-warning",
    danger:  "bg-danger",
    gold:    "bg-gold",
  }[color] || "bg-accent";

  return (
    <div className={`w-full ${className}`}>
      {(label || showValue) && (
        <div className="flex justify-between items-center mb-1.5">
          {label && <span className="text-xs text-text-secondary">{label}</span>}
          {showValue && <span className="text-xs text-text-secondary mono ml-auto">{pct}%</span>}
        </div>
      )}
      <div className="h-1.5 bg-surface-3 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full progress-fill ${barColor}`}
          style={{ width: `${pct}%` }}
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
        />
      </div>
    </div>
  );
}
