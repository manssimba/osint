"use client";

import { useCallback, useEffect, useState } from "react";
import { api, timeAgo } from "@/lib/api";
import type { Conflict, Health, Source, SourceType } from "@/lib/types";
import { TypeBadge } from "@/components/badges";

const IDENTIFIER_PLACEHOLDER: Record<SourceType, string> = {
  telegram_web: "@channel or t.me/channel",
  telegram_mtproto: "@channel or t.me/channel",
  rss: "https://example.com/feed.xml",
};

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [type, setType] = useState<SourceType>("telegram_web");
  const [identifier, setIdentifier] = useState("");
  const [name, setName] = useState("");
  const [conflictId, setConflictId] = useState("");
  const [interval, setIntervalSeconds] = useState(300);
  const [submitting, setSubmitting] = useState(false);

  const refresh = useCallback(() => {
    api<Source[]>("/sources").then(setSources).catch((e) => setError(e.message));
    api<Conflict[]>("/conflicts")
      .then((c) => {
        setConflicts(c);
        setConflictId((prev) => prev || (c[0] ? String(c[0].id) : ""));
      })
      .catch(() => {});
    api<Health>("/health").then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 15_000);
    return () => clearInterval(t);
  }, [refresh]);

  async function addSource(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await api<Source>("/sources", {
        method: "POST",
        body: JSON.stringify({
          conflict_id: Number(conflictId),
          type,
          identifier,
          name: name || null,
          poll_interval_seconds: interval,
        }),
      });
      setIdentifier("");
      setName("");
      setNotice("Source added — it will be polled within ~15 seconds.");
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed to add source");
    } finally {
      setSubmitting(false);
    }
  }

  async function toggle(source: Source) {
    await api(`/sources/${source.id}`, {
      method: "PATCH",
      body: JSON.stringify({ enabled: !source.enabled }),
    }).catch((e) => setError(e.message));
    refresh();
  }

  async function pollNow(source: Source) {
    await api(`/sources/${source.id}/poll`, { method: "POST" }).catch((e) => setError(e.message));
    setNotice(`Polling ${source.name} within ~15 seconds.`);
  }

  async function remove(source: Source) {
    if (!confirm(`Delete "${source.name}" and all its ${source.item_count} items?`)) return;
    await api(`/sources/${source.id}`, { method: "DELETE" }).catch((e) => setError(e.message));
    refresh();
  }

  const mtprotoAvailable = health?.telegram_mtproto_available ?? false;

  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="mb-3 text-sm font-semibold text-zinc-200">Add source</h2>
        <form onSubmit={addSource} className="flex flex-wrap items-end gap-3">
          <label className="text-xs text-zinc-500">
            Type
            <select
              value={type}
              onChange={(e) => setType(e.target.value as SourceType)}
              className="mt-1 block rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1.5 text-sm text-zinc-200"
            >
              <option value="telegram_web">Telegram (no API keys)</option>
              <option value="telegram_mtproto" disabled={!mtprotoAvailable}>
                Telegram API{mtprotoAvailable ? "" : " — needs TELEGRAM_API_ID/HASH"}
              </option>
              <option value="rss">RSS / Atom feed</option>
            </select>
          </label>
          <label className="flex-1 text-xs text-zinc-500">
            {type === "rss" ? "Feed URL" : "Channel"}
            <input
              required
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              placeholder={IDENTIFIER_PLACEHOLDER[type]}
              className="mt-1 block w-full min-w-52 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200 placeholder:text-zinc-600"
            />
          </label>
          <label className="text-xs text-zinc-500">
            Name (optional)
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 block w-40 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200"
            />
          </label>
          <label className="text-xs text-zinc-500">
            Conflict
            <select
              value={conflictId}
              onChange={(e) => setConflictId(e.target.value)}
              className="mt-1 block rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1.5 text-sm text-zinc-200"
            >
              {conflicts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-zinc-500">
            Poll every (s)
            <input
              type="number"
              min={30}
              max={86400}
              value={interval}
              onChange={(e) => setIntervalSeconds(Number(e.target.value))}
              className="mt-1 block w-24 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200"
            />
          </label>
          <button
            disabled={submitting || !conflictId}
            className="rounded-md bg-amber-500/90 px-4 py-1.5 text-sm font-medium text-zinc-950 hover:bg-amber-400 disabled:opacity-50"
          >
            Add
          </button>
        </form>
        {!mtprotoAvailable && (
          <p className="mt-2 text-xs text-zinc-600">
            The keyless Telegram type reads public channel web previews. For full history and
            preview-disabled channels, set TELEGRAM_API_ID / TELEGRAM_API_HASH (free at
            my.telegram.org) and run the one-time login — see README.
          </p>
        )}
      </section>

      {error && (
        <div className="rounded-md border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-md border border-sky-500/30 bg-sky-500/10 px-4 py-3 text-sm text-sky-300">
          {notice}
        </div>
      )}

      <section className="overflow-x-auto rounded-lg border border-zinc-800">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="bg-zinc-900 text-left text-xs text-zinc-500">
            <tr>
              <th className="px-4 py-2 font-medium">Source</th>
              <th className="px-4 py-2 font-medium">Type</th>
              <th className="px-4 py-2 font-medium">Items</th>
              <th className="px-4 py-2 font-medium">Last poll</th>
              <th className="px-4 py-2 font-medium">Status</th>
              <th className="px-4 py-2 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800/70">
            {sources.map((source) => (
              <tr key={source.id} className="bg-zinc-900/40">
                <td className="px-4 py-2">
                  <div className="font-medium text-zinc-200">{source.name}</div>
                  <div className="max-w-72 truncate text-xs text-zinc-500" title={source.identifier}>
                    {source.identifier}
                  </div>
                </td>
                <td className="px-4 py-2">
                  <TypeBadge type={source.type} />
                </td>
                <td className="px-4 py-2 text-zinc-300">{source.item_count.toLocaleString()}</td>
                <td className="px-4 py-2 text-zinc-400" title={source.last_polled_at ?? undefined}>
                  {timeAgo(source.last_polled_at)}
                </td>
                <td className="px-4 py-2">
                  {!source.enabled ? (
                    <span className="text-xs text-zinc-500">disabled</span>
                  ) : source.last_error ? (
                    <span className="block max-w-56 truncate text-xs text-red-400" title={source.last_error}>
                      {source.last_error}
                    </span>
                  ) : (
                    <span className="text-xs text-emerald-400">ok</span>
                  )}
                </td>
                <td className="px-4 py-2">
                  <div className="flex gap-2 text-xs">
                    <button onClick={() => toggle(source)} className="text-zinc-400 hover:text-zinc-100">
                      {source.enabled ? "Disable" : "Enable"}
                    </button>
                    <button onClick={() => pollNow(source)} className="text-sky-400 hover:text-sky-300">
                      Poll now
                    </button>
                    <button onClick={() => remove(source)} className="text-red-400 hover:text-red-300">
                      Delete
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {sources.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-sm text-zinc-500">
                  No sources yet — add one above.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </div>
  );
}
