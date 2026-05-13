import { create } from 'zustand'

interface PlayerState {
  currentTime: number
  duration: number
  isPlaying: boolean
  targetTimestamp: number | null
  setCurrentTime: (t: number) => void
  setDuration: (d: number) => void
  setIsPlaying: (p: boolean) => void
  setTargetTimestamp: (seconds: number) => void
  clearTargetTimestamp: () => void
}

export const usePlayerStore = create<PlayerState>((set) => ({
  currentTime: 0,
  duration: 0,
  isPlaying: false,
  targetTimestamp: null,

  setCurrentTime: (t) => set({ currentTime: t }),
  setDuration: (d) => set({ duration: d }),
  setIsPlaying: (p) => set({ isPlaying: p }),
  setTargetTimestamp: (seconds) => set({ targetTimestamp: seconds }),
  clearTargetTimestamp: () => set({ targetTimestamp: null }),
}))
