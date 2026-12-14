export function Card({ children, className = "", accent, onClick }) {
  const accentClass = accent === "gold" ? "card-accent-gold" : accent === "blue" ? "card-accent-top" : "";
  const interactiveClass = onClick ? "cursor-pointer hover:bg-surface-2 transition-colors duration-150" : "";
  return (
    <div
      className={`glass p-5 ${accentClass} ${interactiveClass} ${className}`}
      onClick={onClick}
    >
      {children}
    </div>
  );
}

export function CardHeader({ title, subtitle, icon: Icon, action }) {
  return (
    <div className="flex items-start justify-between mb-4">
      <div className="flex items-center gap-3">
        {Icon && (
          <div className="p-2 bg-accent/10 rounded-lg">
            <Icon size={18} className="text-accent" />
          </div>
        )}
        <div>
          <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
          {subtitle && <p className="text-xs text-text-secondary mt-0.5">{subtitle}</p>}
        </div>
      </div>
      {action && <div className="ml-4 shrink-0">{action}</div>}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, trend, accent = false }) {
  return (
    <div className={`glass p-5 ${accent ? "card-accent-top" : ""}`}>
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-medium text-text-secondary uppercase tracking-wider">{label}</span>
        {Icon && (
          <div className="p-1.5 bg-surface-3 rounded-md">
            <Icon size={14} className="text-text-secondary" />
          </div>
        )}
      </div>
      <p className="text-2xl font-semibold text-text-primary">{value}</p>
      {trend != null && (
        <p className={`text-xs mt-1 ${trend >= 0 ? "text-success" : "text-danger"}`}>
          {trend >= 0 ? "▲" : "▼"} {Math.abs(trend)} from last run
        </p>
      )}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      {Icon && (
        <div className="p-4 bg-surface-2 rounded-full mb-4">
          <Icon size={28} className="text-text-muted" />
        </div>
      )}
      <h3 className="text-sm font-semibold text-text-primary mb-1">{title}</h3>
      {description && <p className="text-sm text-text-secondary max-w-sm">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Skeleton({ className = "" }) {
  return <div className={`bg-surface-3 animate-pulse rounded ${className}`} />;
}

export function Divider({ className = "" }) {
  return <hr className={`border-surface-4 my-4 ${className}`} />;
}
