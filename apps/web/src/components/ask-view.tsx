import {
  CircleAlertIcon,
  CircleCheckIcon,
  CircleXIcon,
  CornerDownLeftIcon,
  FileTextIcon,
  type LucideIcon,
  MessageSquareTextIcon,
  ShieldAlertIcon,
  TriangleAlertIcon,
} from "lucide-react"
import { type KeyboardEvent, useEffect, useId, useRef, useState } from "react"

import { Markdownish } from "@/components/markdownish"
import { PipelineTrace } from "@/components/pipeline-trace"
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
  InputGroupTextarea,
} from "@/components/ui/input-group"
import { Kbd } from "@/components/ui/kbd"
import {
  Message,
  MessageContent,
  MessageFooter,
  MessageGroup,
  MessageHeader,
} from "@/components/ui/message"
import { Spinner } from "@/components/ui/spinner"
import {
  type Answer,
  ask,
  type Citation,
  errorMessage,
  isAbortError,
  type QueryOptions,
  sectionSlugOf,
} from "@/lib/api"

type OpenDocument = (documentId: string, sectionId?: string, site?: string) => void

const EXAMPLE_QUESTIONS = [
  "What should I do when REG-104 occurs?",
  "What TCP port is used for GX500 management?",
  "Is Site Alpha currently vulnerable to REG-104?",
]

type StatusPresentation = {
  icon: LucideIcon
  variant: "secondary" | "outline"
}

const ANSWER_STATUS: Record<string, StatusPresentation> = {
  answered: { icon: CircleCheckIcon, variant: "secondary" },
  abstained: { icon: ShieldAlertIcon, variant: "outline" },
}

type Pending = { id: number; question: string; startedAt: number; controller: AbortController }
type Failure = { question: string; message: string }

function citationKey(citation: Citation) {
  return `${citation.document_id}|${citation.section_id}`
}

function uniqueCitations(citations: Citation[]) {
  const seen = new Map<string, Citation>()
  for (const citation of citations) {
    seen.set(citationKey(citation), citation)
  }
  return [...seen.values()]
}

function QuestionBubble({ text }: { text: string }) {
  return (
    <Message align="end">
      <MessageContent>
        <div className="max-w-[85%] self-end rounded-lg bg-muted px-3 py-2 whitespace-pre-wrap">
          {text}
        </div>
      </MessageContent>
    </Message>
  )
}

function AskProgress({ startedAt, onCancel }: { startedAt: number; onCancel: () => void }) {
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [])

  const seconds = Math.max(0, Math.floor((now - startedAt) / 1000))
  return (
    <div className="flex items-center gap-3 rounded-lg border px-3 py-2">
      <Spinner className="text-muted-foreground" />
      <span className="min-w-0 flex-1">Retrieving evidence and generating…</span>
      <span className="text-muted-foreground tabular-nums">{seconds} s</span>
      <Button variant="outline" size="sm" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  )
}

function CitationList({
  citations,
  onOpenDocument,
}: {
  citations: Citation[]
  onOpenDocument: OpenDocument
}) {
  const labelId = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <span id={labelId} className="text-xs font-medium text-muted-foreground">
        Citations
      </span>
      <ul aria-labelledby={labelId} className="flex flex-wrap gap-1.5">
        {citations.map((citation) => (
          <li key={citationKey(citation)} className="max-w-full">
            <Button
              variant="outline"
              size="sm"
              className="max-w-full"
              onClick={() => onOpenDocument(citation.document_id, citation.section_id)}
            >
              <FileTextIcon data-icon="inline-start" />
              <span className="min-w-0 truncate font-mono text-xs">
                {citation.document_id} › {sectionSlugOf(citation.section_id)}
              </span>
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

function InvalidCitationList({ citations }: { citations: Citation[] }) {
  const labelId = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <span id={labelId} className="text-xs font-medium text-muted-foreground">
        Rejected citations
      </span>
      <ul aria-labelledby={labelId} className="flex flex-col gap-1">
        {citations.map((citation) => (
          <li
            key={citationKey(citation)}
            className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground"
          >
            <span className="min-w-0 truncate font-mono">
              {citation.document_id} › {sectionSlugOf(citation.section_id)}
            </span>
            <Badge variant="outline" className="text-muted-foreground">
              <CircleXIcon data-icon="inline-start" />
              failed validation
            </Badge>
          </li>
        ))}
      </ul>
    </div>
  )
}

function AnswerResult({
  answer,
  onOpenDocument,
}: {
  answer: Answer
  onOpenDocument: OpenDocument
}) {
  const status = ANSWER_STATUS[answer.status] ?? ANSWER_STATUS.abstained
  const StatusIcon = status.icon
  // Documents opened from an answer are fetched under the site the answer was
  // produced for, so its citations stay resolvable after a header scope change.
  const openFromAnswer: OpenDocument = (documentId, sectionId) =>
    onOpenDocument(documentId, sectionId, answer.site ?? "")
  const citations = answer.status === "answered" ? uniqueCitations(answer.citations) : []
  const invalidCitations = uniqueCitations(answer.invalid_citations ?? [])
  const warnings = [...new Set(answer.warnings ?? [])]
  const rerank = "rerank" in answer.models ? "rerank on" : "rerank off"

  return (
    <div className="flex flex-col gap-4">
      <MessageGroup>
        <QuestionBubble text={answer.question} />
        <Message align="start">
          <MessageContent>
            <MessageHeader className="gap-2 px-0">
              Assistant
              <Badge variant={status.variant}>
                <StatusIcon data-icon="inline-start" />
                {answer.status}
              </Badge>
            </MessageHeader>
            <Markdownish>{answer.answer}</Markdownish>
            {citations.length > 0 && (
              <CitationList citations={citations} onOpenDocument={openFromAnswer} />
            )}
            {invalidCitations.length > 0 && <InvalidCitationList citations={invalidCitations} />}
            {warnings.length > 0 && (
              <Alert>
                <TriangleAlertIcon />
                <AlertTitle>Validation warnings</AlertTitle>
                <AlertDescription>
                  <ul className="flex list-disc flex-col gap-1 pl-4">
                    {warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                </AlertDescription>
              </Alert>
            )}
            <MessageFooter className="flex-wrap gap-x-1.5 px-0 font-normal">
              <span>Site {answer.site || "none (common only)"}</span>
              <span aria-hidden="true">·</span>
              <span>{answer.strategy} strategy</span>
              <span aria-hidden="true">·</span>
              <span>{rerank}</span>
              <span aria-hidden="true">·</span>
              <span>prompt {answer.prompt_version}</span>
            </MessageFooter>
          </MessageContent>
        </Message>
      </MessageGroup>
      <PipelineTrace
        latency={answer.latency_ms}
        models={answer.models}
        retrieval={answer.retrieval}
        evidenceIds={answer.evidence_ids}
        onOpenDocument={openFromAnswer}
      />
    </div>
  )
}

export function AskView({
  options,
  onOpenDocument,
}: {
  options: QueryOptions
  onOpenDocument: OpenDocument
}) {
  const [question, setQuestion] = useState("")
  const [pending, setPending] = useState<Pending | null>(null)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [failure, setFailure] = useState<Failure | null>(null)
  // The ref guards double submits within one render and lets a cancel
  // invalidate an in-flight response that resolves after it.
  const pendingRef = useRef<Pending | null>(null)
  const requestSeq = useRef(0)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => () => pendingRef.current?.controller.abort(), [])

  const submit = (text: string) => {
    const trimmed = text.trim()
    if (!trimmed || pendingRef.current) {
      return
    }
    requestSeq.current += 1
    const next: Pending = {
      id: requestSeq.current,
      question: trimmed,
      startedAt: Date.now(),
      controller: new AbortController(),
    }
    pendingRef.current = next
    setPending(next)
    setFailure(null)
    ask(trimmed, options, next.controller.signal)
      .then((result) => {
        if (requestSeq.current === next.id) {
          setAnswer(result)
        }
      })
      .catch((error: unknown) => {
        if (requestSeq.current === next.id && !isAbortError(error)) {
          setFailure({ question: trimmed, message: errorMessage(error) })
        }
      })
      .finally(() => {
        if (requestSeq.current === next.id) {
          pendingRef.current = null
          setPending(null)
        }
      })
  }

  const cancel = () => {
    const current = pendingRef.current
    if (!current) {
      return
    }
    requestSeq.current += 1
    current.controller.abort()
    pendingRef.current = null
    setPending(null)
    inputRef.current?.focus()
  }

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Escape" && pendingRef.current) {
      event.preventDefault()
      cancel()
      return
    }
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit(question)
    }
  }

  const askExample = (example: string) => {
    setQuestion(example)
    submit(example)
  }

  const body = (() => {
    switch (true) {
      case pending !== null:
        return (
          <MessageGroup>
            <QuestionBubble text={pending.question} />
            <AskProgress startedAt={pending.startedAt} onCancel={cancel} />
          </MessageGroup>
        )
      case failure !== null:
        return (
          <Alert variant="destructive">
            <CircleAlertIcon />
            <AlertTitle>The answer could not be produced</AlertTitle>
            <AlertDescription>{failure.message}</AlertDescription>
            <AlertAction>
              <Button variant="outline" size="sm" onClick={() => submit(failure.question)}>
                Retry
              </Button>
            </AlertAction>
          </Alert>
        )
      case answer !== null:
        return <AnswerResult answer={answer} onOpenDocument={onOpenDocument} />
      default:
        return (
          <Empty className="border">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <MessageSquareTextIcon />
              </EmptyMedia>
              <EmptyTitle>Ask a grounded question</EmptyTitle>
              <EmptyDescription>
                Answers cite approved documentation and abstain when the evidence does not cover the
                question.
              </EmptyDescription>
            </EmptyHeader>
            <EmptyContent>
              <ul className="flex w-full flex-col gap-2">
                {EXAMPLE_QUESTIONS.map((example) => (
                  <li key={example}>
                    <Button
                      variant="outline"
                      className="h-auto w-full justify-start py-2 text-left whitespace-normal"
                      onClick={() => askExample(example)}
                    >
                      {example}
                    </Button>
                  </li>
                ))}
              </ul>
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
          submit(question)
        }}
      >
        {/* has-disabled also matches the disabled submit button; only a disabled field should dim the group. */}
        <InputGroup className="has-disabled:bg-transparent has-disabled:opacity-100 dark:has-disabled:bg-input/30">
          <InputGroupTextarea
            ref={inputRef}
            data-query-input
            aria-label="Question"
            placeholder="Ask about the Orion platform…"
            rows={2}
            className="max-h-48"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <InputGroupAddon align="block-end">
            <span className="flex items-center gap-1 text-xs font-normal">
              <Kbd>Enter</Kbd> to ask
              <span className="hidden sm:inline">
                · <Kbd>Shift</Kbd> + <Kbd>Enter</Kbd> for a new line
              </span>
            </span>
            <InputGroupButton
              type="submit"
              variant="default"
              size="sm"
              className="ml-auto"
              disabled={pending !== null || question.trim() === ""}
            >
              <CornerDownLeftIcon data-icon="inline-start" />
              Ask
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      </form>
      {body}
    </div>
  )
}
