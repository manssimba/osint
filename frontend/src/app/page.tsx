"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { Conflict, Item, ItemPage, Source, Stats } from "@/lib/types";
import { ItemCard } from "@/components/ItemCard";

const PAGE_SIZE = 50;

interface Filters {
  conflict_id: string;
  source_id: string;
  lang: string;
  q: string;
}

const EMPTY_FILTERS: Filters = { conflict_id: "", source_id: "", lang: "", q: "" };

function buildParams(filters: Filters, cursor: number): string {
  const params = new URLSearchParams();
  params.set("limit", String(PAGE_SIZE));
  if (cursor) params.set("cursor", String(cursor));
  if (filters.conflict_id) params.set("conflict_id", filters.conflict_id);
  if (filters.source_id) params.set("source_id", filters.source_id);
  if (filters.lang) params.set("lang", filters.lang);
  if (filters.q) params.set("q", filters.q);
  return params.toString();
}

export default function FeedPage() {
  const [items, setItems] = useState<Item[]>([]);
  const [nextCursor, setNextCursor] = useState<number | null>(null);
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [searchInput, setSearchInput] = useState("");
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const filtersRef = useRef(filters);
  filtersRef.current = filters;

  const loadFirstPage = useCallback(async (f: Filters) => {
    setError(null);
    try {
      const page = await api<ItemPage>(`/items?${buildParams(f, 0)}`);
      setItems(page.items);
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed to load feed");
    } finally {
      setLoading(false);
    }
  }, []);

  async function loadMore() {
    if (nextCursor == null) return;
    try {
      const page = await api<ItemPage>(`/items?${buildParams(filters, nextCursor)}`);
      setItems((prev) => {
        const seen = new Set(prev.map((i) => i.id));
        return [...prev, ...page.items.filter((i) => !seen.has(i.id))];
      });
      setNextCursor(page.next_cursor);
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed to load more");
    }
  }

  useEffect(() => {
    loadFirstPage(filters);
  }, [filters, loadFirstPage]);

  useEffect(() => {
    api<Conflict[]>("/conflicts").then(setConflicts).catch(() => {});
    api<Source[]>("/sources").then(setSources).catch(() => {});
    const refreshStats = () => api<Stats>("/stats").then(setStats).catch(() => {});
    refreshStats();
    // periodically merge fresh items into the top of the feed
    const interval = setInterval(async () => {
      refreshStats();
      try {
        const page = await api<ItemPage>(`/items?${buildParams(filtersRef.current, 0)}`);
        setItems((prev) => {
          const fresh = new Set(page.items.map((i) => i.id));
          return [...page.items, ...prev.filter((i) => !fresh.has(i.id))];
        });
      } catch {
        // transient refresh failure; keep current feed
      }
    }, 30_000);
    return () => clearInterval(interval);
  }, []);

  const langs = Array.from(
    new Set(items.map((i) => i.original_lang).filter((l): l is string => !!l))
  ).sort();

  return (
    <div className="space-y-4">
      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatTile label="Total items" value={stats.total_items} />
          <StatTile label="Last 24h" value={stats.items_last_24h} />
          <StatTile label="Active sources" value={stats.active_sources} />
          <StatTile label="Translation queue" value={stats.pending_translations} />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <form
          className="flex flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setLoading(true);
            setFilters({ ...filters, q: searchInput.trim() });
          }}
        >
          <input
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Full-text search (original + translated)…"
            className="w-full min-w-40 flex-1 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm placeholder:text-zinc-600 focus:border-zinc-600 focus:outline-none"
          />
        </form>
        <FilterSelect
          value={filters.conflict_id}
          onChange={(v) => setFilters({ ...filters, conflict_id: v, source_id: "" })}
          options={conflicts.map((c) => [String(c.id), c.name])}
          placeholder="All conflicts"
        />
        <FilterSelect
          value={filters.source_id}
          onChange={(v) => setFilters({ ...filters, source_id: v })}
          options={sources
            .filter((s) => !filters.conflict_id || String(s.conflict_id) === filters.conflict_id)
            .map((s) => [String(s.id), s.name])}
          placeholder="All sources"
        />
        <FilterSelect
          value={filters.lang}
          onChange={(v) => setFilters({ ...filters, lang: v })}
          options={langs.map((l) => [l, l.toUpperCase()])}
          placeholder="All languages"
        />
        {(filters.q || filters.conflict_id || filters.source_id || filters.lang) && (
          <button
            onClick={() => {
              setSearchInput("");
              setFilters(EMPTY_FILTERS);
            }}
            className="rounded-md border border-zinc-800 px-3 py-1.5 text-sm text-zinc-400 hover:bg-zinc-800"
          >
            Clear
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-md border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <p className="py-12 text-center text-sm text-zinc-500">Loading feed…</p>
      ) : items.length === 0 ? (
        <p className="py-12 text-center text-sm text-zinc-500">
          No items yet. The worker polls enabled sources every few minutes — or add
          sources on the Sources page and hit “Poll now”.
        </p>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <ItemCard key={item.id} item={item} />
          ))}
        </div>
      )}

      {nextCursor != null && !loading && (
        <div className="flex justify-center py-4">
          <button
            onClick={loadMore}
            className="rounded-md border border-zinc-700 px-4 py-2 text-sm text-zinc-300 hover:bg-zinc-800"
          >
            Load more
          </button>
        </div>
      )}
    </div>
  );
}

function StatTile({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 px-4 py-3">
      <div className="text-xl font-semibold text-zinc-100">{value.toLocaleString()}</div>
      <div className="text-xs text-zinc-500">{label}</div>
    </div>
  );
}

function FilterSelect({
  value,
  onChange,
  options,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  options: [string, string][];
  placeholder: string;
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1.5 text-sm text-zinc-300 focus:border-zinc-600 focus:outline-none"
    >
      <option value="">{placeholder}</option>
      {options.map(([v, label]) => (
        <option key={v} value={v}>
          {label}
        </option>
      ))}
    </select>
  );
}
