// 설정 › 목소리(SPEC 5.4, 9). 서버 목록(GET /voices)의 첫 목소리가 기본이다.
export function chosenVoice(voices, voiceId) {
  if (voices.some((v) => v.id === voiceId)) return voiceId
  return voices[0]?.id ?? null
}
