import type { QueryOptions } from "@/lib/api"

// Storage can throw (private mode, blocked site data) or hold stale shapes, so
// every read and write is guarded and falls back to defaults.
const STORAGE_KEY = "orion-console:prefs"

export const DEFAULT_PREFS: QueryOptions = { site: "", strategy: "section", rerank: false }

export function loadPrefs(): QueryOptions {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return DEFAULT_PREFS
    }
    const parsed: unknown = JSON.parse(raw)
    if (typeof parsed !== "object" || parsed === null) {
      return DEFAULT_PREFS
    }
    const record = parsed as Record<string, unknown>
    return {
      site: typeof record.site === "string" ? record.site : DEFAULT_PREFS.site,
      strategy:
        typeof record.strategy === "string" && record.strategy
          ? record.strategy
          : DEFAULT_PREFS.strategy,
      rerank: typeof record.rerank === "boolean" ? record.rerank : DEFAULT_PREFS.rerank,
    }
  } catch {
    return DEFAULT_PREFS
  }
}

export function savePrefs(prefs: QueryOptions): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs))
  } catch {
    // Persistence is a convenience; the in-memory choice still applies.
  }
}
