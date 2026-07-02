"use client";

import { useState } from "react";
import { api, timeAgo } from "@/lib/api";
import type { Item } from "@/lib/types";
import { LangBadge, StatusBadge, TypeBadge } from "@/components/badges";

export function ItemCard({ item }: { item: Item }) {
  const hasTranslation = item.translation_status === "done" && item.translated_text;
  const [showOriginal, setShowOriginal] = useState(!hasTranslation);
  const [requeued, setRequeued] = useState(false);

  const text = showOriginal || !hasTranslation ? item.original_text : item.translated_text;
  const photos = item.media.filter((m) => m.type === "photo" && m.url);
  const videos = item.media.filter((m) => m.type === "video");

  async function retranslate() {
    try {
      await api(`/items/${item.id}/retranslate`, { method: "POST" });
      setRequeued(true);
    } catch {
      // surfaced via status on next refresh
    }
  }

  return (
    <article className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-zinc-500">
        <TypeBadge type={item.source_type} />
        <span className="font-medium text-zinc-300">{item.source_name}</span>
        {item.author && <span className="italic">fwd {item.author}</span>}
        <LangBadge lang={item.original_lang} />
        <StatusBadge status={requeued ? "pending" : item.translation_status} />
        <span className="ml-auto" title={item.published_at ?? item.fetched_at}>
          {timeAgo(item.published_at ?? item.fetched_at)}
        </span>
        {item.url && (
          <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-zinc-500 hover:text-zinc-200" title="Open original">
            ↗
          </a>
        )}
      </div>

      <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-zinc-200">{text}</p>

      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
        {hasTranslation && (
          <button
            onClick={() => setShowOriginal(!showOriginal)}
            className="text-sky-400 hover:text-sky-300"
          >
            {showOriginal ? "Show translation" : `Show original (${item.original_lang ?? "?"})`}
          </button>
        )}
        {item.translation_status === "failed" && !requeued && (
          <button onClick={retranslate} className="text-red-400 hover:text-red-300">
            Retry translation
          </button>
        )}
        {videos.length > 0 && item.url && (
          <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-zinc-400 hover:text-zinc-200">
            ▶ {videos.length > 1 ? `${videos.length} videos` : "video"}
          </a>
        )}
      </div>

      {photos.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {photos.slice(0, 4).map((photo, i) => (
            <a key={i} href={item.url ?? photo.url!} target="_blank" rel="noopener noreferrer">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={photo.url!}
                alt="attached media"
                loading="lazy"
                className="h-40 rounded-md border border-zinc-800 object-cover"
                onError={(e) => {
                  e.currentTarget.parentElement!.style.display = "none";
                }}
              />
            </a>
          ))}
        </div>
      )}
    </article>
  );
}
