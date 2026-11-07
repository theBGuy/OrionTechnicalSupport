import { Children, isValidElement, type ReactNode } from "react"
import Markdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

import {
  CodeBlock,
  CodeBlockActions,
  CodeBlockContent,
  CodeBlockCopyButton,
  CodeBlockHeader,
  CodeBlockTitle,
} from "@/components/ui/code-block"
import { cn } from "@/lib/utils"

type CodeProps = { className?: string; children?: ReactNode }

// Fenced blocks go through CodeBlock (copyable) instead of a bare <pre>.
function FencedCode({ children }: { children?: ReactNode }) {
  const code = Children.toArray(children)[0]
  const props: CodeProps = isValidElement<CodeProps>(code) ? code.props : {}
  const text = typeof props.children === "string" ? props.children.replace(/\n$/, "") : ""
  const language = /language-(\S+)/.exec(props.className ?? "")?.[1] ?? "Code"
  return (
    <CodeBlock size="sm">
      <CodeBlockHeader>
        <CodeBlockTitle>{language}</CodeBlockTitle>
        <CodeBlockActions>
          <CodeBlockCopyButton value={text} />
        </CodeBlockActions>
      </CodeBlockHeader>
      <CodeBlockContent>{text}</CodeBlockContent>
    </CodeBlock>
  )
}

const HEADING = "text-sm font-medium"

// `node` is react-markdown's AST handle; it must not reach the DOM.
const components: Components = {
  h1: ({ node: _node, className, ...props }) => (
    <h1 className={cn(HEADING, className)} {...props} />
  ),
  h2: ({ node: _node, className, ...props }) => (
    <h2 className={cn(HEADING, className)} {...props} />
  ),
  h3: ({ node: _node, className, ...props }) => (
    <h3 className={cn(HEADING, className)} {...props} />
  ),
  h4: ({ node: _node, className, ...props }) => (
    <h4 className={cn(HEADING, className)} {...props} />
  ),
  h5: ({ node: _node, className, ...props }) => (
    <h5 className={cn(HEADING, className)} {...props} />
  ),
  h6: ({ node: _node, className, ...props }) => (
    <h6 className={cn(HEADING, className)} {...props} />
  ),
  p: ({ node: _node, className, ...props }) => (
    <p className={cn("text-sm leading-relaxed", className)} {...props} />
  ),
  ul: ({ node: _node, className, ...props }) => (
    <ul className={cn("flex list-disc flex-col gap-1 pl-5", className)} {...props} />
  ),
  ol: ({ node: _node, className, ...props }) => (
    <ol className={cn("flex list-decimal flex-col gap-1 pl-5", className)} {...props} />
  ),
  li: ({ node: _node, className, ...props }) => (
    <li className={cn("text-sm leading-relaxed", className)} {...props} />
  ),
  table: ({ node: _node, className, ...props }) => (
    <div className="max-w-full overflow-x-auto">
      <table className={cn("w-full text-sm", className)} {...props} />
    </div>
  ),
  tr: ({ node: _node, className, ...props }) => (
    <tr className={cn("border-b", className)} {...props} />
  ),
  th: ({ node: _node, className, ...props }) => (
    <th className={cn("px-2 py-1.5 text-left font-medium", className)} {...props} />
  ),
  td: ({ node: _node, className, ...props }) => (
    <td className={cn("px-2 py-1.5 align-top", className)} {...props} />
  ),
  blockquote: ({ node: _node, className, ...props }) => (
    <blockquote
      className={cn("border-l-2 border-border pl-3 text-muted-foreground italic", className)}
      {...props}
    />
  ),
  pre: ({ children }) => <FencedCode>{children}</FencedCode>,
  code: ({ node: _node, className, ...props }) => (
    <code className={cn("rounded bg-muted px-1 font-mono text-[0.85em]", className)} {...props} />
  ),
  a: ({ node: _node, className, ...props }) => (
    <a
      className={cn("underline underline-offset-4", className)}
      target="_blank"
      rel="noreferrer"
      {...props}
    />
  ),
}

export function Markdownish({ children, className }: { children: string; className?: string }) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-3 wrap-break-word", className)}>
      <Markdown remarkPlugins={[remarkGfm]} components={components}>
        {children}
      </Markdown>
    </div>
  )
}
