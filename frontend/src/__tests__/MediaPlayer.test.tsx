import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render } from '@testing-library/react'
import { usePlayerStore } from '../store/playerStore'

vi.mock('react-player', () => ({
  default: vi.fn(({ onPlay, onPause }) => (
    <div data-testid="react-player">
      <button onClick={onPlay}>play</button>
      <button onClick={onPause}>pause</button>
    </div>
  )),
}))

import MediaPlayer from '../components/player/MediaPlayer'

describe('MediaPlayer', () => {
  beforeEach(() => {
    usePlayerStore.setState({ targetTimestamp: null, isPlaying: false, currentTime: 0 })
  })

  it('renders without crashing', () => {
    const { getByTestId } = render(<MediaPlayer fileUrl="http://example.com/test.mp3" fileType="audio" />)
    expect(getByTestId('react-player')).toBeInTheDocument()
  })

  it('applies audio height for audio type', () => {
    const { container } = render(<MediaPlayer fileUrl="http://example.com/test.mp3" fileType="audio" />)
    expect(container.firstChild).toHaveClass('h-16')
  })

  it('applies aspect-video class for video type', () => {
    const { container } = render(<MediaPlayer fileUrl="http://example.com/test.mp4" fileType="video" />)
    expect(container.firstChild).toHaveClass('aspect-video')
  })
})
