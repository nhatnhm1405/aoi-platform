export const session = {
  token: "demo",
  position: "Frontend Developer",
  company: "FTI Software",
  durationMin: 30,
  questionCount: 8,
  availableUntil: "Nov 20, 17:00",
  cameraRequired: true,
  hrEmail: "hr@fti.example",
}

export const candidate = {
  name: "Nguyen Van An",
  email: "an.nguyen@example.com",
  phone: "0901 234 567",
}

export const questions = [
  "Tell me about a recent frontend project you are proud of.",
  "How does React decide when to re-render a component?",
  "When would you choose useMemo or useCallback?",
  "How do you handle server state in a React app?",
  "Explain the difference between CSS Grid and Flexbox.",
  "How would you improve the load time of a slow page?",
  "How do you make a form accessible?",
  "Describe how you test a UI component.",
]

// Live mode (issue #51): fake Vietnamese bank questions sent to the real AI.
export const liveQuestions = [
  "Bạn hãy giới thiệu một dự án Java bạn đã tham gia và vai trò của bạn trong dự án đó.",
  "Sự khác nhau giữa interface và abstract class trong Java là gì?",
  "Bạn thiết kế một API REST bằng Spring Boot như thế nào?",
  "Bạn dùng Git khi làm việc nhóm ra sao?",
]

// Same default as INTERVIEW_MAX_FOLLOW_UPS in the API spec.
export const MAX_FOLLOW_UPS = 2

export const mockTranscript =
  "In my last project I built a dashboard with React and TypeScript. I split the data layer with React Query and kept components small, which made testing much easier."

export type TokenStatus = "valid" | "expired" | "invalid"

export function getTokenStatus(token: string): TokenStatus {
  if (token === session.token) return "valid"
  if (token === "expired") return "expired"
  return "invalid"
}
