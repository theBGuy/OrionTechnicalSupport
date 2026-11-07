import { CloudOffIcon, RotateCcwIcon } from "lucide-react"
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react"

import { AppHeader } from "@/components/app-header"
import type { DocTarget } from "@/components/doc-sheet"
import { LoginView } from "@/components/login-view"
import { SearchView } from "@/components/search-view"
import { Button } from "@/components/ui/button"
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty"
import { Spinner } from "@/components/ui/spinner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { TooltipProvider } from "@/components/ui/tooltip"
import {
  errorMessage,
  getMeta,
  isAbortError,
  isUnauthorized,
  logout,
  type Meta,
  type QueryOptions,
  setUnauthorizedHandler,
} from "@/lib/api"
import { DEFAULT_PREFS, loadPrefs, savePrefs } from "@/lib/prefs"

// The sheet is the only importer of the syntax highlighter and, with the ask
// view, of the markdown renderer; loading both as their own chunks keeps the
// entry bundle under Vite's 500 kB warning and off the login path. DocTarget
// stays a type-only import above, which never pulls the chunk.
const DocSheet = lazy(() =>
  import("@/components/doc-sheet").then((module) => ({ default: module.DocSheet })),
)
const AskView = lazy(() =>
  import("@/components/ask-view").then((module) => ({ default: module.AskView })),
)

type Mode = "ask" | "search"

// `checking` covers boot and its retries; `error` is a failure other than 401,
// which says nothing about whether a session exists.
type Session =
  | { status: "checking"; error: string | null }
  | { status: "signed-out"; expired: boolean }
  | { status: "signed-in"; meta: Meta }

const CHECKING: Session = { status: "checking", error: null }
const SIGNED_OUT: Session = { status: "signed-out", expired: false }
const EXPIRED: Session = { status: "signed-out", expired: true }

// Same rule as the theme hotkey: a shortcut never fires while the user types.
function isEditableTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) {
    return false
  }
  if (target.isContentEditable) {
    return true
  }
  return target.closest("input, textarea, select, [contenteditable='true']") !== null
}

// A stored choice the API no longer offers falls back to the default. The site
// list is the session user's grant, so this also drops another user's site.
function reconcilePrefs(prefs: QueryOptions, meta: Meta): QueryOptions {
  return {
    ...prefs,
    site: prefs.site && !meta.sites.includes(prefs.site) ? DEFAULT_PREFS.site : prefs.site,
    strategy: meta.strategies.includes(prefs.strategy)
      ? prefs.strategy
      : (meta.strategies[0] ?? DEFAULT_PREFS.strategy),
  }
}

function SessionCheck({ error, onRetry }: { error: string | null; onRetry: () => void }) {
  return (
    <div className="flex min-h-svh items-center justify-center bg-background px-4">
      {error === null ? (
        <Spinner className="text-muted-foreground" />
      ) : (
        <Empty className="max-w-md">
          <EmptyHeader role="alert">
            <EmptyMedia variant="icon">
              <CloudOffIcon />
            </EmptyMedia>
            <EmptyTitle>Orion API unavailable</EmptyTitle>
            <EmptyDescription>{error}</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button variant="outline" size="sm" onClick={onRetry}>
              <RotateCcwIcon data-icon="inline-start" />
              Retry
            </Button>
          </EmptyContent>
        </Empty>
      )}
    </div>
  )
}

// Everything here is per-session state: signing out unmounts it, so the next
// user starts from a clean console with no open document or stale results.
function ConsoleScreen({
  meta,
  options,
  onOptionsChange,
  onSignedOut,
}: {
  meta: Meta
  options: QueryOptions
  onOptionsChange: (next: QueryOptions) => void
  onSignedOut: () => void
}) {
  const [mode, setMode] = useState<Mode>("ask")
  const [docTarget, setDocTarget] = useState<DocTarget | null>(null)
  const [signingOut, setSigningOut] = useState(false)
  const [signOutError, setSignOutError] = useState<string | null>(null)
  const signingOutRef = useRef(false)
  const docOpen = docTarget !== null

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) {
        return
      }
      // The document sheet is modal; "/" must not pull focus out from under it.
      if (event.defaultPrevented || docOpen || isEditableTarget(event.target)) {
        return
      }
      const input = Array.from(document.querySelectorAll<HTMLElement>("[data-query-input]")).find(
        (element) => element.offsetParent !== null,
      )
      if (input) {
        event.preventDefault()
        input.focus()
      }
    }
    window.addEventListener("keydown", onKeyDown)
    return () => window.removeEventListener("keydown", onKeyDown)
  }, [docOpen])

  const openDocument = useCallback((documentId: string, sectionId?: string, site?: string) => {
    setDocTarget({ documentId, sectionId, site })
  }, [])

  // A failed sign-out keeps the console: the server session may still be live,
  // and showing the login screen would claim otherwise.
  const signOut = () => {
    if (signingOutRef.current) {
      return
    }
    signingOutRef.current = true
    setSigningOut(true)
    setSignOutError(null)
    logout()
      .then(onSignedOut)
      .catch((error: unknown) => setSignOutError(errorMessage(error)))
      .finally(() => {
        signingOutRef.current = false
        setSigningOut(false)
      })
  }

  return (
    <div className="flex min-h-svh flex-col bg-background">
      <AppHeader
        meta={meta}
        options={options}
        onOptionsChange={onOptionsChange}
        signingOut={signingOut}
        signOutError={signOutError}
        onSignOut={signOut}
      />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 py-5">
        <Tabs value={mode} onValueChange={(value) => setMode(value as Mode)} className="gap-4">
          <TabsList>
            <TabsTrigger value="ask">Ask</TabsTrigger>
            <TabsTrigger value="search">Search</TabsTrigger>
          </TabsList>
          <TabsContent value="ask" keepMounted>
            <Suspense fallback={null}>
              <AskView options={options} onOpenDocument={openDocument} />
            </Suspense>
          </TabsContent>
          <TabsContent value="search" keepMounted>
            <SearchView options={options} onOpenDocument={openDocument} />
          </TabsContent>
        </Tabs>
      </main>
      {/* Mounted closed from the start so the chunk loads in the background and
          the first open still animates in; nothing renders while it loads. */}
      <Suspense fallback={null}>
        <DocSheet
          target={docTarget}
          site={options.site}
          onNavigate={setDocTarget}
          onClose={() => setDocTarget(null)}
        />
      </Suspense>
    </div>
  )
}

export function App() {
  const [session, setSession] = useState<Session>(CHECKING)
  const [options, setOptions] = useState<QueryOptions>(loadPrefs)
  const metaRequest = useRef<AbortController | null>(null)

  // Resolves once the console can render; options are reconciled in the same
  // batch, so no view ever runs a query with a site outside the new grant.
  const loadMeta = useCallback(async () => {
    metaRequest.current?.abort()
    const controller = new AbortController()
    metaRequest.current = controller
    const meta = await getMeta(controller.signal)
    setOptions((current) => reconcilePrefs(current, meta))
    setSession({ status: "signed-in", meta })
  }, [])

  const checkSession = useCallback(() => {
    loadMeta().catch((error: unknown) => {
      if (isAbortError(error)) {
        return
      }
      setSession(
        isUnauthorized(error) ? SIGNED_OUT : { status: "checking", error: errorMessage(error) },
      )
    })
  }, [loadMeta])

  // Only a 401 while signed in is an expiry; one during boot or sign-out is
  // the expected answer and is handled by its caller.
  useEffect(() => {
    setUnauthorizedHandler(() =>
      setSession((current) => (current.status === "signed-in" ? EXPIRED : current)),
    )
    return () => setUnauthorizedHandler(null)
  }, [])

  useEffect(() => {
    checkSession()
    return () => metaRequest.current?.abort()
  }, [checkSession])

  useEffect(() => {
    savePrefs(options)
  }, [options])

  const screen = (() => {
    switch (session.status) {
      case "signed-in":
        return (
          <ConsoleScreen
            meta={session.meta}
            options={options}
            onOptionsChange={setOptions}
            onSignedOut={() => setSession(SIGNED_OUT)}
          />
        )
      case "signed-out":
        return <LoginView expired={session.expired} onSignedIn={loadMeta} />
      default:
        return (
          <SessionCheck
            error={session.error}
            onRetry={() => {
              setSession(CHECKING)
              checkSession()
            }}
          />
        )
    }
  })()

  return <TooltipProvider>{screen}</TooltipProvider>
}

export default App
