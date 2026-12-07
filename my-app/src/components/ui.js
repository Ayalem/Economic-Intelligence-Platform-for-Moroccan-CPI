'use client';
import { AlertTriangle, RotateCw } from 'lucide-react';

export function PageHeader({ title, children }) {
  return (
    <header className="mb-10 max-w-[68ch]">
      <h1 className="text-3xl sm:text-4xl font-bold text-ink">{title}</h1>
      {children && <div className="mt-3 text-[17px] leading-relaxed text-muted">{children}</div>}
    </header>
  );
}

/** A titled section separated by a hairline. `surface` puts the body on white (charts, tables). */
export function Section({ title, description, actions, children, surface = true, className = '' }) {
  return (
    <section className={`mb-12 ${className}`}>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3 border-t border-line pt-5">
        <div className="max-w-[72ch]">
          <h2 className="text-xl font-semibold text-ink">{title}</h2>
          {description && <p className="mt-1 text-[15px] leading-relaxed text-muted">{description}</p>}
        </div>
        {actions}
      </div>
      {surface ? <div className="rounded-lg border border-line bg-surface p-3 sm:p-5">{children}</div> : children}
    </section>
  );
}

export function Segmented({ value, onChange, options, label }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap rounded-md border border-line bg-surface p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`rounded px-3 py-1.5 text-sm transition-colors ${
            value === o.value ? 'bg-ink text-white' : 'text-muted hover:text-ink'
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Select({ label, value, onChange, options, id }) {
  return (
    <label htmlFor={id} className="flex flex-col gap-1 text-sm text-muted">
      {label}
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-line bg-surface px-3 py-2 text-[15px] text-ink"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </label>
  );
}

export function Loading({ height = 200, label = 'Chargement des données' }) {
  return (
    <div className="flex items-center justify-center text-sm text-muted" style={{ minHeight: height }} role="status">
      <span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-majorelle" />
      {label}…
    </div>
  );
}

export function ErrorBox({ error, onRetry }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-md border border-rose/30 bg-rose-soft px-4 py-3 text-sm text-ink">
      <AlertTriangle size={18} className="mt-0.5 shrink-0 text-rose" />
      <div className="flex-1">
        <p className="font-medium">Impossible de charger ces données.</p>
        <p className="mt-0.5 text-muted">{error?.message}</p>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="inline-flex items-center gap-1 rounded px-2 py-1 font-medium text-rose hover:bg-white">
          <RotateCw size={14} /> Réessayer
        </button>
      )}
    </div>
  );
}

/** Renders loading / error states and calls children(data) once data is there. */
export function Async({ state, height, children }) {
  if (state.error) return <ErrorBox error={state.error} onRetry={state.reload} />;
  if (!state.data) return <Loading height={height} />;
  return children(state.data);
}

export function Note({ children }) {
  return <p className="mt-3 text-[13px] leading-relaxed text-muted max-w-[80ch]">{children}</p>;
}
