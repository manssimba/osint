export type SourceType = "rss" | "telegram_web" | "telegram_mtproto";

export interface Conflict {
  id: number;
  slug: string;
  name: string;
  description: string | null;
  created_at: string;
}

export interface Source {
  id: number;
  conflict_id: number;
  type: SourceType;
  identifier: string;
  name: string;
  enabled: boolean;
  poll_interval_seconds: number;
  last_polled_at: string | null;
  last_error: string | null;
  last_error_at: string | null;
  created_at: string;
  item_count: number;
}

export interface MediaRef {
  type: "photo" | "video";
  url: string | null;
}

export interface Item {
  id: number;
  source_id: number;
  source_name: string;
  source_type: SourceType;
  conflict_id: number;
  external_id: string;
  url: string | null;
  author: string | null;
  published_at: string | null;
  fetched_at: string;
  original_text: string;
  original_lang: string | null;
  translated_text: string | null;
  translation_status: "skipped" | "pending" | "processing" | "done" | "failed";
  media: MediaRef[];
}

export interface ItemPage {
  items: Item[];
  next_cursor: number | null;
}

export interface Stats {
  total_items: number;
  items_last_24h: number;
  active_sources: number;
  pending_translations: number;
  failed_translations: number;
  by_source: { id: number; name: string; type: SourceType; item_count: number }[];
}

export interface Health {
  status: string;
  ollama_configured: boolean;
  telegram_mtproto_available: boolean;
}
