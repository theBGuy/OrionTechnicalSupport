import { type KeyboardEvent, useRef, useState } from "react"

const KEY_TARGETS: Record<string, (index: number, last: number) => number> = {
  ArrowDown: (index, last) => Math.min(index + 1, last),
  ArrowUp: (index) => Math.max(index - 1, 0),
  Home: () => 0,
  End: (_index, last) => last,
}

// Roving tabindex for a list of buttons: the list is one Tab stop, and
// ArrowUp/ArrowDown/Home/End move focus between its items. Remount the list
// (via `key`) when its contents are replaced so focus restarts at the top.
export function useRovingFocus(count: number) {
  const [active, setActive] = useState(0)
  const items = useRef<Array<HTMLElement | null>>([])
  const current = Math.min(active, Math.max(count - 1, 0))

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const target = KEY_TARGETS[event.key]
    if (!target || count === 0 || event.altKey || event.ctrlKey || event.metaKey) {
      return
    }
    const from = items.current.indexOf(event.target as HTMLElement)
    if (from === -1) {
      return
    }
    event.preventDefault()
    const next = target(from, count - 1)
    setActive(next)
    items.current[next]?.focus()
  }

  const itemProps = (index: number) => ({
    ref: (element: HTMLElement | null) => {
      items.current[index] = element
    },
    tabIndex: index === current ? 0 : -1,
    onFocus: () => setActive(index),
  })

  return { onKeyDown, itemProps }
}
