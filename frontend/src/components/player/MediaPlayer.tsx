import { useEffect, useRef } from 'react'
import ReactPlayer from 'react-player'
import { usePlayerStore } from '../../store/playerStore'

interface Props {
  fileUrl: string
  fileType: 'audio' | 'video'
}

export default function MediaPlayer({ fileUrl, fileType }: Props) {
  const playerRef = useRef<ReactPlayer>(null)
  const { targetTimestamp, isPlaying, setIsPlaying, setCurrentTime, setDuration, clearTargetTimestamp } =
    usePlayerStore()

  useEffect(() => {
    if (targetTimestamp !== null) {
      playerRef.current?.seekTo(targetTimestamp, 'seconds')
      setIsPlaying(true)
      clearTargetTimestamp()
    }
  }, [targetTimestamp, setIsPlaying, clearTargetTimestamp])

  return (
    <div className={`w-full ${fileType === 'audio' ? 'h-16' : 'aspect-video'} bg-surface rounded-lg overflow-hidden`}>
      <ReactPlayer
        ref={playerRef}
        url={fileUrl}
        playing={isPlaying}
        controls
        width="100%"
        height={fileType === 'audio' ? '64px' : '100%'}
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onProgress={({ playedSeconds }) => setCurrentTime(playedSeconds)}
        onDuration={(d) => setDuration(d)}
      />
    </div>
  )
}
