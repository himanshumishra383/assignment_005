import { usePlayerStore } from '../../store/playerStore'

interface Props {
  start: number
  end: number
  text: string
}

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export default function TimestampChip({ start, text }: Props) {
  const setTargetTimestamp = usePlayerStore((s) => s.setTargetTimestamp)

  return (
    <button
      onClick={() => setTargetTimestamp(start)}
      title={text}
      className="inline-flex items-center gap-1 px-2 py-0.5 bg-accent/20 text-accent rounded-full text-xs hover:bg-accent/40 transition-colors"
    >
      <span>▶</span>
      <span>{formatTime(start)}</span>
    </button>
  )
}
