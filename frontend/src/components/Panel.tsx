import type { ReactNode } from "react";

/** Panneau posé sur la carte (feuille qui remonte sur téléphone). */
export function Panel({ children, label }: { children: ReactNode; label: string }) {
  return (
    <section
      aria-label={label}
      className="flex w-full flex-col gap-5 self-start rounded-t-[26px] bg-card p-6 shadow-[0_-12px_32px_-18px_rgba(20,32,51,0.45)] md:max-h-full md:overflow-y-auto md:rounded-[22px] md:p-7 md:shadow-[0_24px_48px_-28px_rgba(20,32,51,0.45)]"
    >
      {children}
    </section>
  );
}

export function Loading({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-3" role="status" aria-live="polite">
      <span className="sr-only">{text}</span>
      {[70, 100, 85, 60].map((w) => (
        <span key={w} className="h-5 animate-pulse rounded-md bg-line/70" style={{ width: `${w}%` }} />
      ))}
    </div>
  );
}

export function ErrorBox({ message, onRetry, retryLabel }: { message: string; onRetry?: () => void; retryLabel?: string }) {
  return (
    <div role="alert" className="rounded-xl bg-high/10 p-4 text-[15px] font-semibold text-high-ink">
      <p>{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="mt-2 min-h-11 underline underline-offset-4">
          {retryLabel}
        </button>
      )}
    </div>
  );
}
