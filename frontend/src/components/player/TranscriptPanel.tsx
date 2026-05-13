import { useEffect, useRef, useState } from 'react'
import { usePlayerStore } from '../../store/playerStore'
import type { TranscriptSegment } from '../../types'

interface Props {
  segments: TranscriptSegment[]
}

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export default function TranscriptPanel({ segments }: Props) {
  const currentTime = usePlayerStore((s) => s.currentTime)
  const setTargetTimestamp = usePlayerStore((s) => s.setTargetTimestamp)
  const [query, setQuery] = useState('')
  const activeRef = useRef<HTMLDivElement>(null)

  const activeIndex = segments.findIndex((s) => currentTime >= s.start && currentTime <= s.end)

  useEffect(() => {
    activeRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [activeIndex])

  const filtered = query
    ? segments.filter((s) => s.text.toLowerCase().includes(query.toLowerCase()))
    : segments

  return (
    <div className="flex flex-col h-full bg-surface/30 rounded-lg">
      <div className="p-2 border-b border-surface">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search transcript..."
          className="w-full bg-surface text-foreground text-sm px-3 py-1.5 rounded outline-none focus:ring-1 focus:ring-accent"
        />
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {filtered.map((seg, i) => {
          const isActive = i === activeIndex
          return (
            <div
              key={i}
              ref={isActive ? activeRef : undefined}
              onClick={() => setTargetTimestamp(seg.start)}
              className={`cursor-pointer rounded px-2 py-1 text-sm transition-colors ${
                isActive
                  ? 'bg-accent/30 text-accent border-l-2 border-accent'
                  : 'hover:bg-surface text-foreground/80'
              }`}
            >
              <span className="text-xs text-foreground/40 mr-2">[{formatTime(seg.start)}]</span>
              {seg.text}
            </div>
          )
        })}
      </div>
    </div>
  )
}
