import {
  ArchiveIcon,
  CircleCheckIcon,
  CircleHelpIcon,
  CircleXIcon,
  type LucideIcon,
  ShieldAlertIcon,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

type StatusStyle = { icon: LucideIcon; className: string }

// Status is always carried by the word; tone only reinforces it.
const DOC_STATUS_STYLES: Record<string, StatusStyle> = {
  current: { icon: CircleCheckIcon, className: "text-muted-foreground" },
  superseded: { icon: CircleXIcon, className: "border-destructive/30 text-destructive" },
  unapproved: { icon: ShieldAlertIcon, className: "border-destructive/30 text-destructive" },
  archived: { icon: ArchiveIcon, className: "text-muted-foreground" },
}

const UNKNOWN_STATUS: StatusStyle = { icon: CircleHelpIcon, className: "text-muted-foreground" }

export function DocStatusBadge({
  status,
  showCurrent = false,
  className,
}: {
  status: string
  showCurrent?: boolean
  className?: string
}) {
  if (status === "current" && !showCurrent) {
    return null
  }
  const style = DOC_STATUS_STYLES[status] ?? UNKNOWN_STATUS
  const Icon = style.icon
  return (
    <Badge variant="outline" className={cn(style.className, className)}>
      <Icon data-icon="inline-start" />
      {status}
    </Badge>
  )
}

export function AuthorityBadge({ level, className }: { level: number; className?: string }) {
  return (
    <Badge variant="secondary" className={cn("tabular-nums", className)}>
      authority {level}
    </Badge>
  )
}
