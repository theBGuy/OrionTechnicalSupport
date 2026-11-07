import { CircleAlertIcon, SearchIcon, SearchXIcon } from "lucide-react"
import { useEffect, useId, useRef, useState } from "react"

import { ArmRanks, PipelineTrace } from "@/components/pipeline-trace"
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

type Submitted = { query: string; seq: number }

type SearchState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "done"; response: SearchResponse; run: number }
  | { status: "error"; message: string }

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

function LoadingRows() {
  return (
    <div className="flex flex-col gap-1">
      <span role="status" className="sr-only">
        Searching…
      </span>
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
  const [submitted, setSubmitted] = useState<Submitted | null>(null)
  const [state, setState] = useState<SearchState>({ status: "idle" })
  const runs = useRef(0)
  const { site, strategy, rerank } = options

  // Re-runs the submitted query whenever the scope controls change, so the
  // results on screen always match the header's settings.
  useEffect(() => {
    if (!submitted) {
      return
    }
    const controller = new AbortController()
    setState({ status: "loading" })
    search(submitted.query, { site, strategy, rerank }, RESULT_LIMIT, controller.signal)
      .then((response) => {
        runs.current += 1
        setState({ status: "done", response, run: runs.current })
      })
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setState({ status: "error", message: errorMessage(error) })
        }
      })
    return () => controller.abort()
  }, [submitted, site, strategy, rerank])

  const submit = (text: string) => {
    const trimmed = text.trim()
    if (!trimmed) {
      return
    }
    setSubmitted((previous) => ({ query: trimmed, seq: (previous?.seq ?? 0) + 1 }))
  }

  const searchExample = (example: string) => {
    setQuery(example)
    submit(example)
  }

  const body = (() => {
    switch (state.status) {
      case "loading":
        return <LoadingRows />
      case "error":
        return (
          <Alert variant="destructive">
            <CircleAlertIcon />
            <AlertTitle>Search failed</AlertTitle>
            <AlertDescription>{state.message}</AlertDescription>
            <AlertAction>
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  setSubmitted((previous) => previous && { ...previous, seq: previous.seq + 1 })
                }
              >
                Retry
              </Button>
            </AlertAction>
          </Alert>
        )
      case "done": {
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
            data-query-input
            type="search"
            enterKeyHint="search"
            aria-label="Search query"
            placeholder="Search documents, IDs, error codes…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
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
