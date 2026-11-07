import { useCallback, useEffect, useRef, useState } from "react"

import { AppHeader } from "@/components/app-header"
import { AskView } from "@/components/ask-view"
import { DocSheet, type DocTarget } from "@/components/doc-sheet"
import { SearchView } from "@/components/search-view"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { TooltipProvider } from "@/components/ui/tooltip"
import { errorMessage, getMeta, isAbortError, type Meta, type QueryOptions } from "@/lib/api"
import { DEFAULT_PREFS, loadPrefs, savePrefs } from "@/lib/prefs"

type Mode = "ask" | "search"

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

// A stored choice the API no longer offers falls back to the default.
function reconcilePrefs(prefs: QueryOptions, meta: Meta): QueryOptions {
  return {
    ...prefs,
    site: prefs.site && !meta.sites.includes(prefs.site) ? DEFAULT_PREFS.site : prefs.site,
    strategy: meta.strategies.includes(prefs.strategy)
      ? prefs.strategy
      : (meta.strategies[0] ?? DEFAULT_PREFS.strategy),
  }
}

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [metaError, setMetaError] = useState<string | null>(null)
  const metaRequest = useRef<AbortController | null>(null)
  const [options, setOptions] = useState<QueryOptions>(loadPrefs)
  const [mode, setMode] = useState<Mode>("ask")
  const [docTarget, setDocTarget] = useState<DocTarget | null>(null)
  const docOpen = docTarget !== null

  const loadMeta = useCallback(() => {
    metaRequest.current?.abort()
    const controller = new AbortController()
    metaRequest.current = controller
    setMetaError(null)
    getMeta(controller.signal)
      .then((loaded) => {
        setMeta(loaded)
        setOptions((current) => reconcilePrefs(current, loaded))
      })
      .catch((error: unknown) => {
        if (!isAbortError(error)) {
          setMetaError(errorMessage(error))
        }
      })
  }, [])

  useEffect(() => {
    loadMeta()
    return () => metaRequest.current?.abort()
  }, [loadMeta])

  useEffect(() => {
    savePrefs(options)
  }, [options])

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

  return (
    <TooltipProvider>
      <div className="flex min-h-svh flex-col bg-background">
        <AppHeader
          meta={meta}
          metaError={metaError}
          onRetryMeta={loadMeta}
          options={options}
          onOptionsChange={setOptions}
        />
        <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 py-5">
          <Tabs value={mode} onValueChange={(value) => setMode(value as Mode)} className="gap-4">
            <TabsList>
              <TabsTrigger value="ask">Ask</TabsTrigger>
              <TabsTrigger value="search">Search</TabsTrigger>
            </TabsList>
            <TabsContent value="ask" keepMounted>
              <AskView options={options} onOpenDocument={openDocument} />
            </TabsContent>
            <TabsContent value="search" keepMounted>
              <SearchView options={options} onOpenDocument={openDocument} />
            </TabsContent>
          </Tabs>
        </main>
        <DocSheet
          target={docTarget}
          site={options.site}
          onNavigate={setDocTarget}
          onClose={() => setDocTarget(null)}
        />
      </div>
    </TooltipProvider>
  )
}

export default App
