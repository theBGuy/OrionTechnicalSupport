import { InfoIcon, LogOutIcon, MoonIcon, SunIcon } from "lucide-react"
import { useSyncExternalStore } from "react"

import { useTheme } from "@/components/theme-provider"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Field, FieldLabel } from "@/components/ui/field"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import type { Meta, QueryOptions, SessionUser } from "@/lib/api"

// ToggleGroup values must be non-empty; "none" stands for the API's empty site.
const NO_SITE = "none"

// The primitive marks the pressed item with bg-muted alone, which is barely
// distinguishable from rest; the active scope must read at a glance.
const PRESSED_ITEM =
  "aria-pressed:bg-primary aria-pressed:text-primary-foreground aria-pressed:hover:bg-primary/90 aria-pressed:hover:text-primary-foreground"

const STRATEGY_LABELS: Record<string, string> = {
  section: "Section chunks",
  semantic: "Semantic chunks",
  fixed: "Fixed-size chunks",
}

const DARK_QUERY = "(prefers-color-scheme: dark)"

function subscribeToSystemTheme(onChange: () => void) {
  const media = window.matchMedia(DARK_QUERY)
  media.addEventListener("change", onChange)
  return () => media.removeEventListener("change", onChange)
}

function systemPrefersDark() {
  return window.matchMedia(DARK_QUERY).matches
}

function ThemeToggle() {
  const { theme, setTheme } = useTheme()
  const systemDark = useSyncExternalStore(subscribeToSystemTheme, systemPrefersDark)
  const resolvedDark = theme === "system" ? systemDark : theme === "dark"
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label="Toggle theme"
      onClick={() => setTheme(resolvedDark ? "light" : "dark")}
    >
      {resolvedDark ? <SunIcon /> : <MoonIcon />}
    </Button>
  )
}

function SiteScopeControl({
  sites,
  site,
  onSiteChange,
}: {
  sites: string[]
  site: string
  onSiteChange: (site: string) => void
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="flex items-center gap-0.5">
        <span id="site-scope-label" className="text-sm font-medium">
          Site scope
        </span>
        <Tooltip>
          <TooltipTrigger
            render={<Button variant="ghost" size="icon-xs" aria-label="About site scope" />}
          >
            <InfoIcon />
          </TooltipTrigger>
          <TooltipContent>
            Sites are customer tenants, not permission levels. A site adds its own documents to the
            common corpus; No site searches common documents only.
          </TooltipContent>
        </Tooltip>
      </span>
      <ToggleGroup
        aria-labelledby="site-scope-label"
        variant="outline"
        size="sm"
        spacing={0}
        value={[site || NO_SITE]}
        onValueChange={(values) => {
          // Single-select: pressing the active item would empty the group, so ignore that.
          const next = values[0]
          if (next === undefined) {
            return
          }
          const nextSite = next === NO_SITE ? "" : next
          if (nextSite !== site) {
            onSiteChange(nextSite)
          }
        }}
      >
        <ToggleGroupItem value={NO_SITE} className={PRESSED_ITEM}>
          No site
        </ToggleGroupItem>
        {sites.map((name) => (
          <ToggleGroupItem key={name} value={name} className={PRESSED_ITEM}>
            {name}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </div>
  )
}

function UserChip({
  user,
  signingOut,
  onSignOut,
}: {
  user: SessionUser
  signingOut: boolean
  onSignOut: () => void
}) {
  return (
    <div className="flex min-w-0 items-center gap-1.5">
      <span className="min-w-0 truncate text-sm">
        <span className="sr-only">Signed in as </span>
        {user.username}
      </span>
      <Badge variant="secondary">{user.role}</Badge>
      <Button variant="ghost" size="sm" disabled={signingOut} onClick={onSignOut}>
        <LogOutIcon data-icon="inline-start" />
        Sign out
      </Button>
    </div>
  )
}

export function AppHeader({
  meta,
  options,
  onOptionsChange,
  signingOut,
  signOutError,
  onSignOut,
}: {
  meta: Meta
  options: QueryOptions
  onOptionsChange: (next: QueryOptions) => void
  signingOut: boolean
  signOutError: string | null
  onSignOut: () => void
}) {
  const strategyItems = meta.strategies.map((value) => ({
    value,
    label: STRATEGY_LABELS[value] ?? value,
  }))

  return (
    <header className="border-b">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-3 px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <h1 className="flex items-baseline gap-1.5 font-heading text-base font-medium">
            Orion Support
            <span className="text-sm font-normal text-muted-foreground">console</span>
          </h1>
          {/* ml-auto keeps the session cluster right-aligned when narrow screens wrap it. */}
          <div className="ml-auto flex min-w-0 items-center gap-1">
            <UserChip user={meta.user} signingOut={signingOut} onSignOut={onSignOut} />
            <ThemeToggle />
          </div>
        </div>
        {signOutError !== null && (
          <p className="text-sm text-destructive" role="alert">
            Sign-out failed: {signOutError}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <SiteScopeControl
            sites={meta.sites}
            site={options.site}
            onSiteChange={(site) => onOptionsChange({ ...options, site })}
          />
          <Field orientation="horizontal" className="w-auto gap-2">
            <FieldLabel htmlFor="strategy-select">Strategy</FieldLabel>
            <Select
              items={strategyItems}
              value={options.strategy}
              onValueChange={(value) => {
                if (value && value !== options.strategy) {
                  onOptionsChange({ ...options, strategy: value })
                }
              }}
            >
              <SelectTrigger id="strategy-select" size="sm">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {strategyItems.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field orientation="horizontal" className="w-auto gap-2">
            <Switch
              id="rerank-switch"
              checked={options.rerank}
              onCheckedChange={(rerank) => onOptionsChange({ ...options, rerank })}
            />
            <FieldLabel htmlFor="rerank-switch" className="font-normal">
              Rerank — slower, higher precision
            </FieldLabel>
          </Field>
        </div>
      </div>
    </header>
  )
}
