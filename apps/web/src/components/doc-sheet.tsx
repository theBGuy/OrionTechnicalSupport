import {
  ArchiveIcon,
  ArrowRightIcon,
  CircleAlertIcon,
  CircleXIcon,
  FileTextIcon,
  type LucideIcon,
  ShieldAlertIcon,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { Markdownish } from "@/components/markdownish"
import { PageRange } from "@/components/pipeline-trace"
import { AuthorityBadge } from "@/components/status-badge"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button, buttonVariants } from "@/components/ui/button"
import {
  CodeBlock,
  CodeBlockActions,
  CodeBlockContent,
  CodeBlockCopyButton,
  CodeBlockHeader,
  CodeBlockLine,
  CodeBlockTitle,
} from "@/components/ui/code-block"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { useHighlightedCode } from "@/hooks/use-highlighted-code"
import {
  type DocSection,
  type DocumentView,
  errorMessage,
  getDocument,
  isAbortError,
  originalURL,
} from "@/lib/api"
import { cn } from "@/lib/utils"

// `site` pins the fetch to the scope the document was cited under; without it
// the sheet follows the header's current scope.
export type DocTarget = { documentId: string; sectionId?: string; site?: string }

type LoadState =
  | { status: "loading"; key: string }
  | { status: "ready"; key: string; doc: DocumentView }
  | { status: "error"; key: string; message: string }

type StatusNotice = {
  icon: LucideIcon
  title: string
  variant: "default" | "destructive"
}

const STATUS_NOTICES: Record<string, StatusNotice> = {
  superseded: {
    icon: CircleXIcon,
    title: "SUPERSEDED — do not follow this guidance",
    variant: "destructive",
  },
  unapproved: {
    icon: ShieldAlertIcon,
    title: "UNAPPROVED — not reviewed by Orion Engineering",
    variant: "destructive",
  },
  archived: {
    icon: ArchiveIcon,
    title: "Archived — applies to older installed versions",
    variant: "default",
  },
}

const HIGHLIGHT_MS = 1600

// Names the original's format on the "View original" button.
const SOURCE_FORMAT_LABELS: Record<string, string> = {
  pdf: "PDF",
  pdf_scanned: "Scanned PDF",
  html: "HTML",
  eml: "Email",
  yaml: "YAML",
  markdown: "Markdown",
}

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches
}

function describe(doc: DocumentView) {
  return [
    doc.document_id,
    doc.document_type.replaceAll("_", " "),
    doc.revision ? `rev ${doc.revision}` : null,
    doc.effective_date ? `effective ${doc.effective_date}` : null,
  ]
    .filter(Boolean)
    .join(" · ")
}

function descriptionFor(current: LoadState | null, documentId: string | null) {
  if (current?.status === "ready") {
    return describe(current.doc)
  }
  if (current?.status === "error") {
    return documentId
  }
  return "Loading document…"
}

function YamlSection({ content }: { content: string }) {
  const lines = useHighlightedCode(content, "yaml")
  return (
    <CodeBlock size="sm">
      <CodeBlockHeader>
        <CodeBlockTitle>YAML</CodeBlockTitle>
        <CodeBlockActions>
          <CodeBlockCopyButton value={content} />
        </CodeBlockActions>
      </CodeBlockHeader>
      <CodeBlockContent>
        {lines.map((line, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: lines have no identity beyond position
          <CodeBlockLine key={index}>{line}</CodeBlockLine>
        ))}
      </CodeBlockContent>
    </CodeBlock>
  )
}

function SectionBlock({
  section,
  isConfig,
  highlighted,
}: {
  section: DocSection
  isConfig: boolean
  highlighted: boolean
}) {
  const Heading = section.level <= 2 ? "h2" : "h3"
  const hasPages = section.page_start !== undefined
  return (
    <section
      id={section.section_id}
      className={cn(
        "-mx-2 flex scroll-mt-2 flex-col gap-2 rounded-lg px-2 py-1 transition-shadow",
        highlighted && "ring-2 ring-ring",
      )}
    >
      {(section.heading || hasPages) && (
        <div className="flex items-baseline gap-3">
          {section.heading && (
            <Heading
              className={cn(
                "min-w-0 font-heading font-medium",
                Heading === "h2" ? "text-base" : "text-sm",
              )}
            >
              {section.heading}
            </Heading>
          )}
          <PageRange spans={[section]} className="ml-auto font-sans text-xs" />
        </div>
      )}
      {section.content &&
        (isConfig ? (
          <YamlSection content={section.content} />
        ) : (
          <Markdownish>{section.content}</Markdownish>
        ))}
    </section>
  )
}

function StatusAlert({
  doc,
  onNavigate,
}: {
  doc: DocumentView
  onNavigate: (target: DocTarget) => void
}) {
  if (doc.status === "current") {
    return null
  }
  const notice = STATUS_NOTICES[doc.status] ?? {
    icon: CircleAlertIcon,
    title: `Status: ${doc.status}`,
    variant: "default",
  }
  const Icon = notice.icon
  const successor = doc.status === "superseded" ? doc.superseded_by : null
  return (
    <Alert variant={notice.variant}>
      <Icon />
      <AlertTitle>{notice.title}</AlertTitle>
      {doc.status === "superseded" && (
        <AlertDescription className="flex flex-col items-start gap-2">
          {successor
            ? `This document was replaced by ${successor}.`
            : "No successor document is recorded."}
          {successor && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate({ documentId: successor })}
            >
              View successor {successor}
              <ArrowRightIcon data-icon="inline-end" />
            </Button>
          )}
        </AlertDescription>
      )}
    </Alert>
  )
}

function LoadingBody() {
  return (
    <div className="flex flex-col gap-4 p-4" aria-hidden="true">
      <div className="flex gap-2">
        <Skeleton className="h-5 w-24 rounded-full" />
        <Skeleton className="h-5 w-16 rounded-full" />
      </div>
      {[0, 1, 2].map((block) => (
        <div key={block} className="flex flex-col gap-2">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      ))}
    </div>
  )
}

function DocumentBody({
  doc,
  sectionId,
  onNavigate,
}: {
  doc: DocumentView
  sectionId?: string
  onNavigate: (target: DocTarget) => void
}) {
  const [highlighted, setHighlighted] = useState<string | null>(null)
  const isConfig = doc.document_type === "approved_site_configuration"

  useEffect(() => {
    if (!sectionId) {
      return
    }
    const anchor = document.getElementById(sectionId)
    if (!anchor) {
      return
    }
    anchor.scrollIntoView({ block: "start" })
    if (prefersReducedMotion()) {
      return
    }
    setHighlighted(sectionId)
    const timer = window.setTimeout(() => setHighlighted(null), HIGHLIGHT_MS)
    return () => window.clearTimeout(timer)
  }, [sectionId])

  return (
    <div className="flex flex-col gap-6 p-4">
      <StatusAlert doc={doc} onNavigate={onNavigate} />
      {doc.sections.map((section) => (
        <SectionBlock
          key={section.section_id}
          section={section}
          isConfig={isConfig}
          highlighted={highlighted === section.section_id}
        />
      ))}
      {doc.sections.length === 0 && (
        <p className="text-sm text-muted-foreground">This document has no sections.</p>
      )}
      {doc.supersedes.length > 0 && (
        <nav aria-label="Superseded documents" className="flex flex-col gap-1.5 border-t pt-4">
          <h2 className="text-xs font-medium text-muted-foreground">Supersedes</h2>
          <ul className="flex flex-wrap gap-1.5">
            {doc.supersedes.map((id) => (
              <li key={id}>
                <Button
                  variant="link"
                  size="sm"
                  className="h-auto px-0 font-mono"
                  onClick={() => onNavigate({ documentId: id })}
                >
                  {id}
                </Button>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </div>
  )
}

export function DocSheet({
  target,
  site,
  onNavigate,
  onClose,
}: {
  target: DocTarget | null
  site: string
  onNavigate: (target: DocTarget) => void
  onClose: () => void
}) {
  // The last target stays displayed while the sheet animates closed.
  const [displayed, setDisplayed] = useState<DocTarget | null>(target)
  if (target !== null && target !== displayed) {
    setDisplayed(target)
  }
  const documentId = displayed?.documentId ?? null
  const effectiveSite = displayed?.site ?? site
  const requestKey = documentId ? JSON.stringify([documentId, effectiveSite]) : null
  const [state, setState] = useState<LoadState | null>(null)
  const titleRef = useRef<HTMLHeadingElement>(null)

  // Refetches on every open (a new target object), keeping an already-loaded
  // copy of the same document on screen until the fresh one arrives.
  useEffect(() => {
    if (!displayed || !requestKey) {
      return
    }
    const controller = new AbortController()
    setState((previous) =>
      previous?.key === requestKey && previous.status === "ready"
        ? previous
        : { status: "loading", key: requestKey },
    )
    getDocument(displayed.documentId, effectiveSite, controller.signal)
      .then((doc) => setState({ status: "ready", key: requestKey, doc }))
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setState({ status: "error", key: requestKey, message: errorMessage(error) })
        }
      })
    return () => controller.abort()
  }, [displayed, effectiveSite, requestKey])

  // A state left over from another document reads as loading, never as stale content.
  const current = state && state.key === requestKey ? state : null
  const doc = current?.status === "ready" ? current.doc : null

  return (
    <Sheet
      open={target !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose()
        }
      }}
    >
      <SheetContent
        side="right"
        // The default first-tabbable focus can land on a link at the bottom of the
        // body and scroll it away from the target section; the title sits outside
        // the scroll area.
        initialFocus={titleRef}
        className="w-full gap-0 overflow-hidden data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
      >
        <SheetHeader className="gap-1.5 border-b pr-12">
          <SheetTitle ref={titleRef} tabIndex={-1} className="outline-none">
            {doc?.title ?? documentId}
          </SheetTitle>
          <SheetDescription>{descriptionFor(current, documentId)}</SheetDescription>
          {doc && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <AuthorityBadge level={doc.authority_level} />
              {doc.site_scope !== "COMMON" && (
                <Badge variant="outline">site {doc.site_scope}</Badge>
              )}
              {doc.product && <Badge variant="outline">{doc.product}</Badge>}
              {doc.applicable_versions.map((version) => (
                <Badge key={version} variant="outline" className="font-mono">
                  {version}
                </Badge>
              ))}
              {doc.original_available && (
                // Same site as the sheet's own fetch: the server applies the
                // view's scoping to the original too.
                <a
                  href={originalURL(doc.document_id, effectiveSite)}
                  target="_blank"
                  rel="noopener"
                  className={cn(buttonVariants({ variant: "outline", size: "sm" }), "ml-auto")}
                >
                  <FileTextIcon data-icon="inline-start" />
                  View original · {SOURCE_FORMAT_LABELS[doc.source_format] ?? doc.source_format}
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
            </div>
          )}
        </SheetHeader>
        <ScrollArea className="min-h-0 flex-1">
          {current?.status === "error" && (
            <div className="p-4">
              <Alert variant="destructive">
                <CircleAlertIcon />
                <AlertTitle>Document unavailable</AlertTitle>
                <AlertDescription>{current.message}</AlertDescription>
              </Alert>
            </div>
          )}
          {doc && (
            <DocumentBody
              key={doc.document_id}
              doc={doc}
              sectionId={displayed?.sectionId}
              // Successor/supersedes jumps inherit the pinned scope, so a chain
              // opened from a citation stays readable after a header scope change.
              onNavigate={(next) => onNavigate({ site: displayed?.site, ...next })}
            />
          )}
          {!current || current.status === "loading" ? <LoadingBody /> : null}
        </ScrollArea>
      </SheetContent>
    </Sheet>
  )
}
