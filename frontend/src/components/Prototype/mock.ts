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
  "Bạn hãy giới thiệu một dự án Java bạn đã làm và phần việc của bạn trong dự án đó.",
  "Sự khác nhau giữa interface và abstract class trong Java là gì?",
  "Bạn thiết kế một API REST bằng Spring Boot như thế nào?",
  "Bạn dùng Git khi làm việc nhóm ra sao?",
]

// Sample answers for trying Live mode without a microphone: for each bank
// question, the first answer, then one for each follow-up.
export const liveSampleAnswers = [
  [
    "Em làm một hệ thống đặt lịch khám bằng Spring Boot và PostgreSQL. Em phụ trách API đặt lịch và phần đăng nhập bằng JWT.",
    "Khó nhất là hai người cùng đặt một giờ khám. Em dùng ràng buộc unique trong cơ sở dữ liệu và báo lỗi cho người đặt sau.",
    "Nếu làm lại, em sẽ viết thêm test tích hợp và chia service nhỏ hơn.",
  ],
  [
    "Interface mô tả những gì một lớp làm được, còn abstract class có thể có sẵn trạng thái và code dùng chung. Một lớp chỉ kế thừa một abstract class nhưng cài đặt được nhiều interface.",
    "Em tạo interface cho lớp repository để dùng bản giả khi viết test.",
    "Từ Java 8, interface có default method, nhưng vẫn không có biến của từng đối tượng.",
  ],
  [
    "Em chia thành controller, service và repository. Controller nhận DTO có kiểm tra dữ liệu, service xử lý nghiệp vụ, còn lỗi được gom vào một lớp xử lý chung.",
    "Em dùng mã 400 khi dữ liệu sai, 404 khi không tìm thấy và 409 khi bị xung đột.",
    "Danh sách dài thì em phân trang và giới hạn số bản ghi mỗi trang.",
  ],
  [
    "Mỗi việc em tạo một nhánh riêng từ develop, commit nhỏ, mở pull request và chờ người khác review rồi mới merge.",
    "Khi có xung đột, em cập nhật develop vào nhánh của mình, sửa từng file rồi chạy lại test.",
    "Em viết commit theo kiểu conventional commits để dễ xem lại lịch sử.",
  ],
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
