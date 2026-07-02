"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Conflict } from "@/lib/types";

export default function ConflictsPage() {
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");

  const refresh = useCallback(() => {
    api<Conflict[]>("/conflicts").then(setConflicts).catch((e) => setError(e.message));
  }, []);

  useEffect(refresh, [refresh]);

  async function addConflict(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/conflicts", {
        method: "POST",
        body: JSON.stringify({
          slug: slug || name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""),
          name,
          description: description || null,
        }),
      });
      setName("");
      setSlug("");
      setDescription("");
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed to add conflict");
    }
  }

  async function remove(conflict: Conflict) {
    if (!confirm(`Delete "${conflict.name}"? All its sources and items will be removed.`)) return;
    await api(`/conflicts/${conflict.id}`, { method: "DELETE" }).catch((e) => setError(e.message));
    refresh();
  }

  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="mb-3 text-sm font-semibold text-zinc-200">Add conflict</h2>
        <form onSubmit={addConflict} className="flex flex-wrap items-end gap-3">
          <label className="text-xs text-zinc-500">
            Name
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Sudan Civil War"
              className="mt-1 block w-56 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200 placeholder:text-zinc-600"
            />
          </label>
          <label className="text-xs text-zinc-500">
            Slug (optional)
            <input
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="sudan-civil-war"
              pattern="[a-z0-9-]+"
              className="mt-1 block w-44 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200 placeholder:text-zinc-600"
            />
          </label>
          <label className="flex-1 text-xs text-zinc-500">
            Description (optional)
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 block w-full min-w-52 rounded-md border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-sm text-zinc-200"
            />
          </label>
          <button className="rounded-md bg-amber-500/90 px-4 py-1.5 text-sm font-medium text-zinc-950 hover:bg-amber-400">
            Add
          </button>
        </form>
      </section>

      {error && (
        <div className="rounded-md border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        {conflicts.map((conflict) => (
          <div key={conflict.id} className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-medium text-zinc-100">{conflict.name}</h3>
                <p className="text-xs text-zinc-500">{conflict.slug}</p>
              </div>
              <button
                onClick={() => remove(conflict)}
                className="text-xs text-red-400 hover:text-red-300"
              >
                Delete
              </button>
            </div>
            {conflict.description && (
              <p className="mt-2 text-sm text-zinc-400">{conflict.description}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
