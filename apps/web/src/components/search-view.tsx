import { CircleAlertIcon, SearchIcon, SearchXIcon } from "lucide-react"
import { useCallback, useEffect, useId, useRef, useState } from "react"

import { ArmRanks, PageRange, PipelineTrace } from "@/components/pipeline-trace"
import { useRovingFocus } from "@/components/roving-focus"
import { AuthorityBadge, DocStatusBadge } from "@/components/status-badge"
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import {
  errorMessage,
  isAbortError,
  type QueryOptions,
  type SearchResponse,
  type SearchResult,
  search,
} from "@/lib/api"

type OpenDocument = (documentId: string, sectionId?: string) => void

const RESULT_LIMIT = 10
const EXAMPLE_QUERIES = ["TSB-2026-014", "voice VLAN", "DHCP option 188"]
const SKELETON_ROWS = ["one", "two", "three", "four", "five"]

type Pending = {
  id: number
  query: string
  rerank: boolean
  startedAt: number
  controller: AbortController
}

// The settled outcome on screen; an in-flight search is tracked separately so
// a cancel can fall back to it.
type SearchState =
  | { status: "idle" }
  | { status: "done"; query: string; response: SearchResponse; run: number }
  | { status: "error"; query: string; message: string }

const IDLE: SearchState = { status: "idle" }

function scopeLabel(site: string | undefined) {
  return site ? `common documents and site ${site}` : "common documents only"
}

type RovingItemProps = ReturnType<ReturnType<typeof useRovingFocus>["itemProps"]>

function ResultRow({
  result,
  buttonProps,
  onOpenDocument,
}: {
  result: SearchResult
  buttonProps: RovingItemProps
  onOpenDocument: OpenDocument
}) {
  const id = useId()
  const { hit } = result
  return (
    <li>
      <button
        type="button"
        {...buttonProps}
        aria-labelledby={`${id}-rank ${id}-title`}
        aria-describedby={`${id}-badges ${id}-chunk ${id}-snippet`}
        className="flex w-full min-w-0 flex-col gap-1 rounded-lg px-2 py-2.5 text-left outline-none transition-colors hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
        onClick={() => onOpenDocument(hit.document_id, hit.section_id)}
      >
        <span className="flex w-full min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
          <span className="flex min-w-0 grow basis-48 items-center gap-2">
            <span
              id={`${id}-rank`}
              className="w-6 shrink-0 text-right text-xs text-muted-foreground tabular-nums"
            >
              {result.rank}
            </span>
            <span id={`${id}-title`} className="min-w-0 truncate font-medium">
              {hit.title}
            </span>
          </span>
          <span id={`${id}-badges`} className="ml-auto flex shrink-0 items-center gap-1.5">
            <DocStatusBadge status={hit.status} />
            {hit.site_scope !== "COMMON" && <Badge variant="outline">site {hit.site_scope}</Badge>}
            <AuthorityBadge level={hit.authority} />
          </span>
        </span>
        <span id={`${id}-chunk`} className="flex w-full min-w-0 items-center gap-2 pl-8">
          <span className="min-w-0 truncate font-mono text-xs text-muted-foreground">
            {hit.chunk_id}
          </span>
          <PageRange spans={[hit]} />
          <ArmRanks result={result} />
          <span className="shrink-0 font-mono text-[10px] text-muted-foreground tabular-nums">
            rrf {result.rrf_score.toFixed(4)}
          </span>
        </span>
        <span id={`${id}-snippet`} className="line-clamp-2 pl-8 text-muted-foreground">
          {hit.snippet}
        </span>
      </button>
    </li>
  )
}

function ResultList({
  results,
  onOpenDocument,
}: {
  results: SearchResult[]
  onOpenDocument: OpenDocument
}) {
  const { onKeyDown, itemProps } = useRovingFocus(results.length)
  return (
    <ul
      // biome-ignore lint/a11y/noRedundantRoles: Safari drops list semantics from unstyled lists
      role="list"
      aria-label="Search results"
      className="flex flex-col gap-1"
      onKeyDown={onKeyDown}
    >
      {results.map((result, index) => (
        <ResultRow
          key={result.hit.chunk_id}
          result={result}
          buttonProps={itemProps(index)}
          onOpenDocument={onOpenDocument}
        />
      ))}
    </ul>
  )
}

function SearchProgress({
  rerank,
  startedAt,
  onCancel,
}: {
  rerank: boolean
  startedAt: number
  onCancel: () => void
}) {
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [])

  const seconds = Math.max(0, Math.floor((now - startedAt) / 1000))
  return (
    <div className="flex items-center gap-3 rounded-lg border px-3 py-2">
      <Spinner className="text-muted-foreground" />
      <span className="min-w-0 flex-1">{rerank ? "Reranking…" : "Searching…"}</span>
      <span className="text-muted-foreground tabular-nums">{seconds} s</span>
      <Button variant="outline" size="sm" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  )
}

function LoadingRows() {
  return (
    <div className="flex flex-col gap-1">
      {SKELETON_ROWS.map((row) => (
        <div key={row} aria-hidden="true" className="flex flex-col gap-1.5 px-2 py-2.5">
          <div className="flex items-center gap-2">
            <Skeleton className="h-4 w-6" />
            <Skeleton className="h-4 max-w-72 flex-1" />
            <Skeleton className="h-5 w-24 rounded-full" />
          </div>
          <Skeleton className="ml-8 h-3 w-56 max-w-[calc(100%-2rem)]" />
          <Skeleton className="ml-8 h-4 w-[calc(100%-2rem)]" />
          <Skeleton className="ml-8 h-4 w-2/3" />
        </div>
      ))}
    </div>
  )
}

export function SearchView({
  options,
  onOpenDocument,
}: {
  options: QueryOptions
  onOpenDocument: OpenDocument
}) {
  const [query, setQuery] = useState("")
  const [state, setState] = useState<SearchState>(IDLE)
  const [pending, setPending] = useState<Pending | null>(null)
  // The refs let a cancel or a newer search invalidate a response that
  // resolves after it, without waiting for a render.
  const pendingRef = useRef<Pending | null>(null)
  const requestSeq = useRef(0)
  const runs = useRef(0)
  // The query the screen is about: the one in flight, else the one whose
  // outcome is shown. A scope change re-runs it.
  const activeQuery = useRef<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const { site, strategy, rerank } = options

  const startSearch = useCallback((text: string, scope: QueryOptions) => {
    pendingRef.current?.controller.abort()
    requestSeq.current += 1
    const next: Pending = {
      id: requestSeq.current,
      query: text,
      rerank: scope.rerank,
      startedAt: Date.now(),
      controller: new AbortController(),
    }
    pendingRef.current = next
    activeQuery.current = text
    setPending(next)
    // A cancel falls back to the last results, never to an older failure.
    setState((current) => (current.status === "error" ? IDLE : current))
    search(text, scope, RESULT_LIMIT, next.controller.signal)
      .then((response) => {
        if (requestSeq.current === next.id) {
          runs.current += 1
          setState({ status: "done", query: text, response, run: runs.current })
        }
      })
      .catch((error: unknown) => {
        if (requestSeq.current === next.id && !isAbortError(error)) {
          setState({ status: "error", query: text, message: errorMessage(error) })
        }
      })
      .finally(() => {
        if (requestSeq.current === next.id) {
          pendingRef.current = null
          setPending(null)
        }
      })
  }, [])

  // Re-runs the active query whenever the scope controls change, so the
  // results on screen always match the header's settings.
  useEffect(() => {
    if (activeQuery.current !== null) {
      startSearch(activeQuery.current, { site, strategy, rerank })
    }
  }, [startSearch, site, strategy, rerank])

  useEffect(() => () => pendingRef.current?.controller.abort(), [])

  const submit = (text: string) => {
    const trimmed = text.trim()
    if (!trimmed) {
      return
    }
    startSearch(trimmed, options)
  }

  const cancel = () => {
    const current = pendingRef.current
    if (!current) {
      return
    }
    requestSeq.current += 1
    current.controller.abort()
    pendingRef.current = null
    activeQuery.current = state.status === "done" ? state.query : null
    setPending(null)
    inputRef.current?.focus()
  }

  const searchExample = (example: string) => {
    setQuery(example)
    submit(example)
  }

  const body = (() => {
    switch (true) {
      case pending !== null:
        return (
          <div className="flex flex-col gap-3">
            <SearchProgress
              rerank={pending.rerank}
              startedAt={pending.startedAt}
              onCancel={cancel}
            />
            <LoadingRows />
          </div>
        )
      case state.status === "error":
        return (
          <Alert variant="destructive">
            <CircleAlertIcon />
            <AlertTitle>Search failed</AlertTitle>
            <AlertDescription>{state.message}</AlertDescription>
            <AlertAction>
              <Button variant="outline" size="sm" onClick={() => startSearch(state.query, options)}>
                Retry
              </Button>
            </AlertAction>
          </Alert>
        )
      case state.status === "done": {
        const { response } = state
        return (
          <div className="flex flex-col gap-3">
            {response.results.length > 0 ? (
              <ResultList
                key={state.run}
                results={response.results}
                onOpenDocument={onOpenDocument}
              />
            ) : (
              <Empty className="border">
                <EmptyHeader>
                  <EmptyMedia variant="icon">
                    <SearchXIcon />
                  </EmptyMedia>
                  <EmptyTitle>No eligible documents matched</EmptyTitle>
                  <EmptyDescription>
                    Site scope limits eligibility: this search covered {scopeLabel(response.site)}.
                    Try another site scope or different terms.
                  </EmptyDescription>
                </EmptyHeader>
              </Empty>
            )}
            <div className="flex flex-col gap-1 border-t pt-3">
              <p className="text-xs text-muted-foreground">
                {response.results.length} results for “{response.query}” · {response.strategy}{" "}
                strategy · {scopeLabel(response.site)}
              </p>
              <PipelineTrace
                variant="compact"
                latency={response.latency_ms}
                onOpenDocument={onOpenDocument}
              />
            </div>
          </div>
        )
      }
      default:
        return (
          <Empty className="border">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <SearchIcon />
              </EmptyMedia>
              <EmptyTitle>Search the approved corpus</EmptyTitle>
              <EmptyDescription>Exact IDs like TSB-2026-014 work well.</EmptyDescription>
            </EmptyHeader>
            <EmptyContent>
              <div className="flex flex-wrap justify-center gap-2">
                {EXAMPLE_QUERIES.map((example) => (
                  <Button
                    key={example}
                    variant="outline"
                    size="sm"
                    onClick={() => searchExample(example)}
                  >
                    {example}
                  </Button>
                ))}
              </div>
            </EmptyContent>
          </Empty>
        )
    }
  })()

  return (
    <div className="flex flex-col gap-4">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          submit(query)
        }}
      >
        {/* has-disabled also matches the disabled submit button; only a disabled field should dim the group. */}
        <InputGroup className="has-disabled:bg-transparent has-disabled:opacity-100 dark:has-disabled:bg-input/30">
          <InputGroupAddon>
            <SearchIcon />
          </InputGroupAddon>
          <InputGroupInput
            ref={inputRef}
            data-query-input
            type="search"
            enterKeyHint="search"
            aria-label="Search query"
            placeholder="Search documents, IDs, error codes…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              // Only while a search runs; otherwise Escape keeps its native clear.
              if (event.key === "Escape" && pendingRef.current) {
                event.preventDefault()
                cancel()
              }
            }}
          />
          <InputGroupAddon align="inline-end">
            <InputGroupButton type="submit" variant="secondary" disabled={query.trim() === ""}>
              Search
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      </form>
      {body}
    </div>
  )
}
