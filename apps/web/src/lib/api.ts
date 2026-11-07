// Client for the Go API (`orion serve`), reached through the Vite `/api` proxy.
// Types mirror the Go structs' JSON. Go encodes an empty slice as `null`, so
// every fetcher coalesces nullable arrays once here and the UI never sees null.

export type Role = "technician" | "engineer" | "admin"

// `sites` is the user's grant; the server applies it to every request.
export type SessionUser = { username: string; role: Role; sites: string[] }

export type Meta = {
  user: SessionUser
  // Already grant-filtered by the server.
  sites: string[]
  strategies: string[]
  models: { embedding: string; generation: string; rerank: string }
  prompt_version: string
}

// 1-based page range; present only for paginated sources (pdf, pdf_scanned).
export type PageSpan = { page_start?: number; page_end?: number }

export type Hit = PageSpan & {
  chunk_id: string
  document_id: string
  section_id?: string
  title: string
  authority: number
  status: string
  site_scope: string
  score: number
  snippet: string
}

export type SearchResult = {
  rank: number
  rrf_score: number
  // Absent (or 0) means the chunk was not returned by that arm.
  lexical_rank?: number
  vector_rank?: number
  identifier_rank?: number
  rerank_rank?: number
  hit: Hit
}

export type SearchResponse = {
  query: string
  site?: string
  strategy: string
  results: SearchResult[]
  latency_ms: Record<string, number>
}

export type Citation = { document_id: string; section_id: string }

export type AnswerStatus = "answered" | "abstained"

export type Answer = {
  question: string
  site?: string
  strategy: string
  status: AnswerStatus
  answer: string
  citations: Citation[]
  invalid_citations?: Citation[]
  warnings?: string[]
  evidence_ids: string[]
  models: Record<string, string>
  prompt_version: string
  latency_ms: Record<string, number>
  retrieval?: SearchResult[]
}

export type DocSection = PageSpan & {
  section_id: string
  heading: string
  level: number
  content: string
}

export type DocumentView = {
  document_id: string
  title: string
  document_type: string
  product: string | null
  applicable_versions: string[]
  revision: string | null
  effective_date: string | null
  status: string
  supersedes: string[]
  superseded_by: string | null
  authority_level: number
  site_scope: string
  source_format: string
  // The rendered original can be opened at originalURL().
  original_available: boolean
  sections: DocSection[]
}

export type QueryOptions = { site: string; strategy: string; rerank: boolean }

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = "ApiError"
    this.status = status
  }
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError"
}

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) {
    return error.message
  }
  return String(error)
}

const LOGIN_PATH = "/login"

let unauthorizedHandler: (() => void) | null = null

// Session expiry is detected here, once, for every caller: any 401 outside the
// credential exchange means the session is gone. Callers still get the error.
export function setUnauthorizedHandler(fn: (() => void) | null): void {
  unauthorizedHandler = fn
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init)
  const text = await response.text()
  let body: unknown = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }
  if (response.status === 401 && path !== LOGIN_PATH) {
    unauthorizedHandler?.()
  }
  if (!response.ok) {
    const serverMessage =
      typeof body === "object" && body !== null && "error" in body && typeof body.error === "string"
        ? body.error
        : null
    throw new ApiError(
      serverMessage ?? `Request failed: ${response.status} ${response.statusText}`.trim(),
      response.status,
    )
  }
  return body as T
}

function postJSON<T>(path: string, payload: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  })
}

function queryPayload(query: string, options: QueryOptions, k?: number) {
  return {
    query,
    site: options.site || undefined,
    strategy: options.strategy,
    rerank: options.rerank,
    k,
  }
}

type Nullable<T, K extends keyof T> = Omit<T, K> & { [P in K]: T[P] | null }

export async function login(
  username: string,
  password: string,
  signal?: AbortSignal,
): Promise<SessionUser> {
  const raw = await postJSON<{ user: SessionUser }>(LOGIN_PATH, { username, password }, signal)
  return raw.user
}

// A 401 means the server had already ended the session, which is the outcome
// the caller asked for.
export async function logout(): Promise<void> {
  try {
    await request<null>("/logout", { method: "POST" })
  } catch (error) {
    if (!isUnauthorized(error)) {
      throw error
    }
  }
}

export function getMeta(signal?: AbortSignal): Promise<Meta> {
  return request<Meta>("/meta", { signal })
}

export async function search(
  query: string,
  options: QueryOptions,
  k: number,
  signal?: AbortSignal,
): Promise<SearchResponse> {
  const raw = await postJSON<Nullable<SearchResponse, "results">>(
    "/search",
    queryPayload(query, options, k),
    signal,
  )
  return { ...raw, results: raw.results ?? [] }
}

export async function ask(
  question: string,
  options: QueryOptions,
  signal?: AbortSignal,
): Promise<Answer> {
  const raw = await postJSON<Nullable<Answer, "citations" | "evidence_ids">>(
    "/ask",
    queryPayload(question, options),
    signal,
  )
  return { ...raw, citations: raw.citations ?? [], evidence_ids: raw.evidence_ids ?? [] }
}

export async function getDocument(
  documentId: string,
  site: string,
  signal?: AbortSignal,
): Promise<DocumentView> {
  const raw = await request<
    Nullable<DocumentView, "sections" | "applicable_versions" | "supersedes">
  >(`/documents/${encodeURIComponent(documentId)}?site=${encodeURIComponent(site)}`, { signal })
  return {
    ...raw,
    sections: raw.sections ?? [],
    applicable_versions: raw.applicable_versions ?? [],
    supersedes: raw.supersedes ?? [],
  }
}

// The server resolves the file from the document's own record under the same
// scoping as getDocument, so this URL works only where the document view does.
export function originalURL(documentId: string, site: string): string {
  return `/api/documents/${encodeURIComponent(documentId)}/original?site=${encodeURIComponent(site)}`
}

// Chunk ids are `<document_id>#<section-slug>#<n>`; the document id is the part
// before the first "#".
export function documentIdOf(chunkId: string): string {
  const hash = chunkId.indexOf("#")
  return hash === -1 ? chunkId : chunkId.slice(0, hash)
}

// Section ids are `<document_id>#<slug>`; the slug is what follows the first "#".
export function sectionSlugOf(sectionId: string): string {
  const hash = sectionId.indexOf("#")
  return hash === -1 ? sectionId : sectionId.slice(hash + 1)
}
