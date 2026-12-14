export function Input({
  label,
  hint,
  error,
  icon: Icon,
  className = "",
  wrapperClassName = "",
  ...props
}) {
  return (
    <div className={`flex flex-col gap-1.5 ${wrapperClassName}`}>
      {label && (
        <label className="text-sm font-medium text-text-secondary">
          {label}
        </label>
      )}
      <div className="relative">
        {Icon && (
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted pointer-events-none">
            <Icon size={15} />
          </span>
        )}
        <input
          className={`
            w-full bg-surface-2 border rounded-lg px-3 py-2 text-sm
            text-text-primary placeholder-text-muted
            transition-colors duration-150
            focus:outline-none focus:border-accent focus:bg-surface-1
            disabled:opacity-50 disabled:cursor-not-allowed
            ${error ? "border-danger" : "border-surface-4 hover:border-text-muted"}
            ${Icon ? "pl-9" : ""}
            ${className}
          `}
          {...props}
        />
      </div>
      {error && <p className="text-xs text-danger">{error}</p>}
      {hint && !error && <p className="text-xs text-text-muted">{hint}</p>}
    </div>
  );
}

export function Textarea({ label, hint, error, className = "", wrapperClassName = "", ...props }) {
  return (
    <div className={`flex flex-col gap-1.5 ${wrapperClassName}`}>
      {label && (
        <label className="text-sm font-medium text-text-secondary">{label}</label>
      )}
      <textarea
        className={`
          w-full bg-surface-2 border rounded-lg px-3 py-2 text-sm
          text-text-primary placeholder-text-muted resize-y min-h-[80px]
          transition-colors duration-150
          focus:outline-none focus:border-accent focus:bg-surface-1
          disabled:opacity-50
          ${error ? "border-danger" : "border-surface-4 hover:border-text-muted"}
          ${className}
        `}
        {...props}
      />
      {error && <p className="text-xs text-danger">{error}</p>}
      {hint && !error && <p className="text-xs text-text-muted">{hint}</p>}
    </div>
  );
}

export function Select({ label, hint, error, className = "", wrapperClassName = "", children, ...props }) {
  return (
    <div className={`flex flex-col gap-1.5 ${wrapperClassName}`}>
      {label && (
        <label className="text-sm font-medium text-text-secondary">{label}</label>
      )}
      <select
        className={`
          w-full bg-surface-2 border rounded-lg px-3 py-2 text-sm
          text-text-primary cursor-pointer
          transition-colors duration-150
          focus:outline-none focus:border-accent
          disabled:opacity-50
          ${error ? "border-danger" : "border-surface-4 hover:border-text-muted"}
          ${className}
        `}
        {...props}
      >
        {children}
      </select>
      {error && <p className="text-xs text-danger">{error}</p>}
      {hint && !error && <p className="text-xs text-text-muted">{hint}</p>}
    </div>
  );
}

export function Toggle({ label, description, checked, onChange, disabled }) {
  return (
    <label className={`flex items-start gap-3 cursor-pointer group ${disabled ? "opacity-50 cursor-not-allowed" : ""}`}>
      <div className="relative mt-0.5 shrink-0">
        <input
          type="checkbox"
          className="sr-only"
          checked={checked}
          onChange={onChange}
          disabled={disabled}
        />
        <div className={`
          w-9 h-5 rounded-full transition-colors duration-200
          ${checked ? "bg-accent" : "bg-surface-4"}
        `} />
        <div className={`
          absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow
          transition-transform duration-200
          ${checked ? "translate-x-4" : "translate-x-0"}
        `} />
      </div>
      <div>
        {label && <p className="text-sm font-medium text-text-primary">{label}</p>}
        {description && <p className="text-xs text-text-secondary mt-0.5">{description}</p>}
      </div>
    </label>
  );
}
