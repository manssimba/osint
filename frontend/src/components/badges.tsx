import type { SourceType } from "@/lib/types";
import { LANG_NAMES } from "@/lib/api";

const TYPE_STYLES: Record<SourceType, { label: string; className: string }> = {
  rss: { label: "RSS", className: "bg-amber-500/15 text-amber-300 border-amber-500/30" },
  telegram_web: { label: "Telegram", className: "bg-sky-500/15 text-sky-300 border-sky-500/30" },
  telegram_mtproto: { label: "Telegram API", className: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30" },
};

export function TypeBadge({ type }: { type: SourceType }) {
  const style = TYPE_STYLES[type];
  return (
    <span className={`rounded border px-1.5 py-0.5 text-[11px] font-medium ${style.className}`}>
      {style.label}
    </span>
  );
}

export function LangBadge({ lang }: { lang: string | null }) {
  if (!lang) return null;
  return (
    <span className="rounded border border-zinc-700 bg-zinc-800/60 px-1.5 py-0.5 text-[11px] uppercase text-zinc-400" title={LANG_NAMES[lang] ?? lang}>
      {lang}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  if (status === "done" || status === "skipped") return null;
  const styles: Record<string, string> = {
    pending: "bg-zinc-700/40 text-zinc-400 border-zinc-600/40",
    processing: "bg-violet-500/15 text-violet-300 border-violet-500/30",
    failed: "bg-red-500/15 text-red-300 border-red-500/30",
  };
  const labels: Record<string, string> = {
    pending: "translation queued",
    processing: "translating…",
    failed: "translation failed",
  };
  return (
    <span className={`rounded border px-1.5 py-0.5 text-[11px] ${styles[status] ?? styles.pending}`}>
      {labels[status] ?? status}
    </span>
  );
}
