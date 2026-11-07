import {
  ArrowUpDownIcon,
  BinaryIcon,
  CpuIcon,
  FileStackIcon,
  HashIcon,
  ListOrderedIcon,
  type LucideIcon,
  MergeIcon,
  TextSearchIcon,
  TimerIcon,
  WaypointsIcon,
} from "lucide-react"

import { useRovingFocus } from "@/components/roving-focus"
import { AuthorityBadge, DocStatusBadge } from "@/components/status-badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Separator } from "@/components/ui/separator"
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@/components/ui/trace"
import { documentIdOf, type PageSpan, type SearchResult } from "@/lib/api"
import { cn } from "@/lib/utils"

type OpenDocument = (documentId: string, sectionId?: string) => void

const ARMS = [
  { key: "lexical_rank", short: "lex", label: "lexical" },
  { key: "vector_rank", short: "vec", label: "vector" },
  { key: "identifier_rank", short: "id", label: "identifier" },
  { key: "rerank_rank", short: "rr", label: "rerank" },
] as const

// Per-arm ranks of one fused result; an arm that did not return the chunk is omitted.
export function ArmRanks({ result, className }: { result: SearchResult; className?: string }) {
  const present = ARMS.flatMap((arm) => {
    const rank = result[arm.key] ?? 0
    return rank > 0 ? [{ ...arm, rank }] : []
  })
  if (present.length === 0) {
    return null
  }
  return (
    <span
      className={cn(
        "flex shrink-0 items-center gap-1.5 font-mono text-[10px] text-muted-foreground",
        className,
      )}
    >
      {present.map((arm) => (
        <span key={arm.key} title={`${arm.label} rank ${arm.rank}`}>
          <span aria-hidden="true">
            {arm.short}#{arm.rank}
          </span>
          <span className="sr-only">
            {arm.label} rank {arm.rank}
          </span>
        </span>
      ))}
    </span>
  )
}

// Pages of one chunk, or the merged pages of several chunks from one document.
// Unpaginated sources (html, eml, yaml) render nothing, never a placeholder.
export function PageRange({ spans, className }: { spans: PageSpan[]; className?: string }) {
  const sorted = spans
    .flatMap(({ page_start: start, page_end: end }) =>
      start === undefined ? [] : [[start, end ?? start] as const],
    )
    .sort((a, b) => a[0] - b[0])
  const ranges: Array<[number, number]> = []
  for (const [start, end] of sorted) {
    const last = ranges.at(-1)
    if (last && start <= last[1] + 1) {
      last[1] = Math.max(last[1], end)
    } else {
      ranges.push([start, end])
    }
  }
  if (ranges.length === 0) {
    return null
  }
  const text = ranges
    .map(([start, end]) => (start === end ? `${start}` : `${start}-${end}`))
    .join(", ")
  const single = ranges.length === 1 && ranges[0][0] === ranges[0][1]
  // `relative` anchors the absolute sr-only text here: inside a ScrollArea it
  // would otherwise escape the viewport's clip and make the sheet scrollable.
  return (
    <span
      className={cn(
        "relative shrink-0 font-mono text-[10px] text-muted-foreground tabular-nums",
        className,
      )}
    >
      <span aria-hidden="true">p. {text}</span>
      <span className="sr-only">
        {single ? "page" : "pages"} {text.replaceAll("-", " to ")}
      </span>
    </span>
  )
}

const LATENCY_LABELS: Record<string, string> = {
  embed: "embed",
  lexical: "lexical",
  vector: "vector",
  identifier: "identifier",
  rerank: "rerank",
  generate: "generate",
}

// Keys the stage list renders itself; anything else the API adds is still shown.
const KNOWN_LATENCY_KEYS = new Set([...Object.keys(LATENCY_LABELS), "rerank_failed"])

function extraLatencyKeys(latency: Record<string, number>) {
  return Object.keys(latency).filter((key) => !KNOWN_LATENCY_KEYS.has(key))
}

function formatMs(latency: Record<string, number>, key: string) {
  return key in latency ? `${latency[key]} ms` : "not timed"
}

function plural(count: number, noun: string) {
  return `${count} ${noun}${count === 1 ? "" : "s"}`
}

type Stage = {
  key: string
  icon: LucideIcon
  title: string
  model?: string
  description: string
  status?: "error"
}

function buildStages(
  latency: Record<string, number>,
  models: Record<string, string>,
  retrieval: SearchResult[] | undefined,
  evidenceIds: string[] | undefined,
): Stage[] {
  const stages: Stage[] = [
    {
      key: "embed",
      icon: BinaryIcon,
      title: "Embed query",
      model: models.embed,
      description: formatMs(latency, "embed"),
    },
    {
      key: "lexical",
      icon: TextSearchIcon,
      title: "Lexical search",
      description: formatMs(latency, "lexical"),
    },
    {
      key: "vector",
      icon: WaypointsIcon,
      title: "Vector search",
      description: formatMs(latency, "vector"),
    },
    {
      key: "identifier",
      icon: HashIcon,
      title: "Identifier match",
      description: formatMs(latency, "identifier"),
    },
    {
      key: "fusion",
      icon: MergeIcon,
      title: "RRF fusion",
      description: retrieval ? `top ${retrieval.length} shown` : "",
    },
  ]
  if ("rerank" in latency) {
    const failed = Boolean(latency.rerank_failed)
    stages.push({
      key: "rerank",
      icon: ArrowUpDownIcon,
      title: failed ? "Rerank failed — fused order used" : "Rerank",
      model: models.rerank,
      description: formatMs(latency, "rerank"),
      status: failed ? "error" : undefined,
    })
  }
  if (evidenceIds) {
    stages.push({
      key: "evidence",
      icon: FileStackIcon,
      title: "Evidence",
      description: evidenceIds.length > 0 ? plural(evidenceIds.length, "chunk") : "none eligible",
    })
    stages.push({
      key: "generate",
      icon: CpuIcon,
      title: "Generate",
      model: models.generation,
      description: "generate" in latency ? formatMs(latency, "generate") : "not run",
    })
  }
  for (const key of extraLatencyKeys(latency)) {
    stages.push({ key, icon: TimerIcon, title: key, description: formatMs(latency, key) })
  }
  return stages
}

const ROW_BUTTON =
  "flex w-full min-w-0 flex-wrap items-center gap-x-2 gap-y-1 rounded-md px-1.5 py-1 text-left text-xs outline-none transition-colors hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"

function FusedRankingList({
  retrieval,
  onOpenDocument,
}: {
  retrieval: SearchResult[]
  onOpenDocument: OpenDocument
}) {
  const { onKeyDown, itemProps } = useRovingFocus(retrieval.length)
  return (
    <ol aria-label="Fused ranking" className="flex flex-col gap-0.5" onKeyDown={onKeyDown}>
      {retrieval.map((result, index) => (
        <li key={result.hit.chunk_id}>
          <button
            type="button"
            {...itemProps(index)}
            className={ROW_BUTTON}
            onClick={() => onOpenDocument(result.hit.document_id, result.hit.section_id)}
          >
            <span className="flex min-w-0 grow basis-48 items-center gap-2">
              <span className="w-5 shrink-0 text-right tabular-nums">{result.rank}</span>
              <span className="min-w-0 truncate font-mono text-foreground">
                {result.hit.chunk_id}
              </span>
            </span>
            {/* A row item of its own, so it wraps instead of widening the badge group. */}
            <PageRange spans={[result.hit]} />
            <span className="flex shrink-0 items-center gap-2">
              <ArmRanks result={result} />
              <AuthorityBadge level={result.hit.authority} />
              <DocStatusBadge status={result.hit.status} showCurrent />
            </span>
          </button>
        </li>
      ))}
    </ol>
  )
}

type EvidenceGroup = {
  documentId: string
  chunkIds: string[]
  hit?: SearchResult["hit"]
  sectionId?: string
  // Pages of the group's chunks that appear in the retrieval rows.
  spans: PageSpan[]
}

// Groups evidence chunks by document. Status, authority, and pages come only
// from the retrieval rows; a document absent from them is shown without them.
function groupEvidence(evidenceIds: string[], retrieval: SearchResult[]): EvidenceGroup[] {
  const groups = new Map<string, EvidenceGroup>()
  for (const chunkId of evidenceIds) {
    const documentId = documentIdOf(chunkId)
    const group = groups.get(documentId) ?? { documentId, chunkIds: [], spans: [] }
    group.chunkIds.push(chunkId)
    const match = retrieval.find((result) => result.hit.chunk_id === chunkId)
    if (match) {
      group.spans.push(match.hit)
    }
    if (match && !group.hit) {
      group.hit = match.hit
      group.sectionId = match.hit.section_id
    }
    groups.set(documentId, group)
  }
  for (const group of groups.values()) {
    group.hit ??= retrieval.find((result) => result.hit.document_id === group.documentId)?.hit
  }
  return [...groups.values()]
}

function EvidenceList({
  groups,
  onOpenDocument,
}: {
  groups: EvidenceGroup[]
  onOpenDocument: OpenDocument
}) {
  const { onKeyDown, itemProps } = useRovingFocus(groups.length)
  return (
    <ul
      aria-label="Evidence supplied to the model"
      className="flex flex-col gap-0.5"
      onKeyDown={onKeyDown}
    >
      {groups.map((group, index) => (
        <li key={group.documentId}>
          <button
            type="button"
            {...itemProps(index)}
            className={ROW_BUTTON}
            onClick={() => onOpenDocument(group.documentId, group.sectionId)}
          >
            <span className="min-w-0 grow basis-48 truncate font-mono text-foreground">
              {group.documentId}
            </span>
            <PageRange spans={group.spans} />
            <span className="flex shrink-0 items-center gap-2">
              <span className="tabular-nums">{plural(group.chunkIds.length, "chunk")}</span>
              {group.hit && <DocStatusBadge status={group.hit.status} />}
              {group.hit && <AuthorityBadge level={group.hit.authority} />}
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}

function CompactLatency({ latency }: { latency: Record<string, number> }) {
  const failed = Boolean(latency.rerank_failed)
  const keys = [
    ...["embed", "lexical", "vector", "identifier", "rerank"].filter((key) => key in latency),
    ...extraLatencyKeys(latency),
  ]
  return (
    <p className="text-xs text-muted-foreground tabular-nums">
      {keys.map((key, index) => (
        <span key={key}>
          {index > 0 && " · "}
          <span className={cn(key === "rerank" && failed && "text-destructive")}>
            {LATENCY_LABELS[key] ?? key} {latency[key]} ms
            {key === "rerank" && failed && " (failed — fused order used)"}
          </span>
        </span>
      ))}
    </p>
  )
}

type PipelineTraceProps = {
  latency: Record<string, number>
  models?: Record<string, string>
  retrieval?: SearchResult[]
  evidenceIds?: string[]
  onOpenDocument: OpenDocument
  variant?: "full" | "compact"
  className?: string
}

export function PipelineTrace({
  latency,
  models = {},
  retrieval,
  evidenceIds,
  onOpenDocument,
  variant = "full",
  className,
}: PipelineTraceProps) {
  if (variant === "compact") {
    return (
      <div className={className}>
        <CompactLatency latency={latency} />
      </div>
    )
  }

  const stages = buildStages(latency, models, retrieval, evidenceIds)
  const evidenceGroups = evidenceIds ? groupEvidence(evidenceIds, retrieval ?? []) : []
  const hasDetails = (retrieval?.length ?? 0) > 0 || evidenceGroups.length > 0

  return (
    <Card size="sm" className={className}>
      <CardHeader>
        <CardTitle>How this answer was produced</CardTitle>
        <CardDescription>Pipeline stages in order, with the time each one took.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Trace>
          {stages.map((stage) => {
            const Icon = stage.icon
            return (
              <TraceLine key={stage.key} status={stage.status}>
                <TraceIcon>
                  <Icon />
                </TraceIcon>
                <TraceTitle>
                  {stage.title}
                  {stage.model && <span className="font-mono text-xs"> · {stage.model}</span>}
                </TraceTitle>
                {stage.description && (
                  <TraceDescription className="text-muted-foreground">
                    {stage.description}
                  </TraceDescription>
                )}
              </TraceLine>
            )
          })}
        </Trace>
        {hasDetails && <Separator />}
        {hasDetails && (
          <Trace>
            {retrieval && retrieval.length > 0 && (
              <TraceCollapsible>
                <TraceCollapsibleTrigger>
                  <TraceLine>
                    <TraceIcon>
                      <ListOrderedIcon />
                    </TraceIcon>
                    <TraceTitle>Fused ranking</TraceTitle>
                    <TraceDescription className="text-muted-foreground">
                      {plural(retrieval.length, "result")}
                    </TraceDescription>
                  </TraceLine>
                </TraceCollapsibleTrigger>
                <TraceCollapsibleContent>
                  <FusedRankingList retrieval={retrieval} onOpenDocument={onOpenDocument} />
                </TraceCollapsibleContent>
              </TraceCollapsible>
            )}
            {evidenceGroups.length > 0 && (
              <TraceCollapsible>
                <TraceCollapsibleTrigger>
                  <TraceLine>
                    <TraceIcon>
                      <FileStackIcon />
                    </TraceIcon>
                    <TraceTitle>Evidence supplied to the model</TraceTitle>
                    <TraceDescription className="text-muted-foreground">
                      {plural(evidenceGroups.length, "document")}
                    </TraceDescription>
                  </TraceLine>
                </TraceCollapsibleTrigger>
                <TraceCollapsibleContent>
                  <EvidenceList groups={evidenceGroups} onOpenDocument={onOpenDocument} />
                </TraceCollapsibleContent>
              </TraceCollapsible>
            )}
          </Trace>
        )}
      </CardContent>
    </Card>
  )
}
