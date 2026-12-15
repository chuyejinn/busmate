// 교재 올리기 진행 표시(task20, DEC-085). 화면 없이 vitest로 테스트한다.
import { VOICE_COPY } from './constants'

export const UPLOAD_POLL_MS = 1000

const C = VOICE_COPY.materials
const saving = (p) => p?.state === 'saving'

// 저장 중이면 "23 / 66쪽 저장했어요", 그 전(파일 전송·쪽 읽기)은 한 줄 안내
export const uploadProgressText = (p) =>
  saving(p) ? C.progressSaving(p.pages_done, p.pages_total) : p?.notion ? C.notionReading(p.blocks) : C.progressReading

export const uploadPercent = (p) => (saving(p) && p.pages_total > 0 ? Math.round((p.pages_done / p.pages_total) * 100) : 0)

// 업로드 응답이 올 때까지 GET /materials/progress를 되풀이해 묻는다. 돌려준 함수로 멈춘다.
export function watchUploadProgress(api, onProgress, pollMs = UPLOAD_POLL_MS) {
  let stopped = false
  let timer = null
  const poll = async () => {
    const p = await api('/materials/progress')
      .then((res) => (res.ok ? res.json() : null))
      .catch(() => null)
    if (stopped) return
    if (p) onProgress(p)
    timer = setTimeout(poll, pollMs)
  }
  poll()
  return () => {
    stopped = true
    clearTimeout(timer)
  }
}
