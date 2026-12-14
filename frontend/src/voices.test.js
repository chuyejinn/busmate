import { describe, expect, it } from 'vitest'
import { chosenVoice } from './voices'

const VOICES = [
  { id: 'marin', name: '따뜻한 안내형', sample_url: '/audio/a' },
  { id: 'onyx', name: '차분한 낮은 목소리', sample_url: null },
]

describe('chosenVoice — 설정 화면에 켜 둘 목소리', () => {
  it('서버에 저장된 목소리를 골라요', () => {
    expect(chosenVoice(VOICES, 'onyx')).toBe('onyx')
  })
  it('저장 값이 목록에 없거나 아직 못 받았으면 첫 목소리(기본)예요', () => {
    expect(chosenVoice(VOICES, 'warm')).toBe('marin')
    expect(chosenVoice(VOICES, undefined)).toBe('marin')
  })
  it('목록이 비었으면 아무것도 고르지 않아요', () => {
    expect(chosenVoice([], 'onyx')).toBe(null)
  })
})
