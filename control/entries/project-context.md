# AOI — Project Context

Cập nhật: 15/11/2026 (Asia/Saigon).
Đọc cùng [handoff.md](./handoff.md) trước khi tiếp tục công việc. Đây là context của project, không phải toàn bộ lịch sử chat.

## 1. Project và thư mục làm việc

- AOI = AI Online Interview Platform, dự án internship khoảng 3 tháng (Nov–Jan).
- Mục tiêu: nền tảng phỏng vấn trực tuyến bằng AI, gồm Admin, HR và Candidate; hỗ trợ nội dung phỏng vấn, audio/transcript và đánh giá tham khảo để HR xem xét.
- Project code hiện tại: thư mục chứa `backend/`, `frontend/`, `control/` và file này — tên local là `aoi-platform`.
- Đường dẫn local hiện tại: `D:/FTI Internship (Nov-Jan)/project/aoi-platform`. Khi đổi máy, dùng root của bản checkout đang mở, không phụ thuộc đường dẫn tuyệt đối này.
- Có hai repo nằm cạnh nhau trong `D:/FTI Internship (Nov-Jan)/project/` (người dùng xác nhận ngày 15/11/2026):
  - `aoi-platform/`: repo code, có trên GitHub (`nhatnhm1405/aoi-platform`). Mọi việc coding làm ở đây.
  - `AOI - AI Online Interview Platform/`: repo tài liệu và materials. `docs/` của repo này là bản mới nhất; đọc tài liệu ở đây.
- Hiện trạng repo tài liệu (kiểm tra 15/11, chỉ đọc): là Git repo nhánh `master`, chưa có commit. Repo này cố ý chỉ để local, không có GitHub remote (người dùng chốt ngày 15/11/2026); không đề xuất push hay tạo remote cho nó. Ngày 15/11 đã bỏ dòng ignore `/docs/` trong `.gitignore` của repo này (người dùng duyệt), chỉ còn ignore file tạm/backup của draw.io; `docs/` giờ hiện là untracked, chưa commit. Nó còn chứa một bản `control/` cũ (09/11), không có `entries/` của AOI. Bản `control/` dùng cho AOI là bản trong `aoi-platform/`.
- Project chính được clone từ `fastapi/full-stack-fastapi-template`. Giữ tài liệu upstream làm tham khảo cho đến khi người dùng duyệt sửa.

## 2. Quy tắc người dùng đã chốt

- Dùng trực tiếp bản `control/` của AOI cho quy trình, context và handoff.
- Không tạo tài liệu quản lý/context ở root hoặc nơi khác tùy tiện. Ngày 15/11/2026 người dùng duyệt tạo `CLAUDE.md` ở root, chỉ để trỏ phiên mới tới `control/AGENTS.md` và `control/entries/`; không chép nội dung kit vào đó. Chưa yêu cầu tạo `AGENTS.md` ở root.
- Phải hỏi và được đồng ý trước mọi chỉnh sửa hoặc thao tác thay đổi trạng thái: tạo/sửa/xóa/di chuyển/copy file, cài dependency, khởi động dịch vụ, migration, thay đổi Git, push/deploy, v.v.
- Khi người dùng đã duyệt một phạm vi cụ thể, thực hiện trong đúng phạm vi đó; không tự mở rộng hay hỏi lại từng bước đã được duyệt.
- Được kiểm tra chỉ đọc để nắm hiện trạng. Không đọc/in/upload/commit giá trị bí mật trong `.env`, token hoặc API key.
- Câu hỏi hoặc trao đổi thiết kế không phải quyền triển khai. Không chạy subagent nếu chưa được yêu cầu.
- Trả lời tiếng Việt, rõ và ngắn; người dùng thường muốn “thảo luận nhanh”. Phân biệt điều đã chốt, đề xuất và kết quả đã kiểm chứng.
- Cập nhật chính hai file context/handoff cũng là chỉnh sửa; phải nằm trong phạm vi được duyệt.

## 3. Code hiện có và stack

Đây là code template đã có, chưa đồng nghĩa AOI đã chạy hoặc nghiệp vụ đã hoàn thành:

| Thành phần | Hiện trạng trong template |
| --- | --- |
| Backend | Python >=3.14, FastAPI, Pydantic Settings, SQLModel, Psycopg |
| Database | PostgreSQL; Alembic đã có trong `backend/app/alembic/` |
| Frontend | React + TypeScript + Vite, TanStack, Tailwind/shadcn |
| Đăng nhập | JWT, quản lý user/superuser, khôi phục mật khẩu, email; chưa có đầy đủ phân quyền AOI Admin/HR/Candidate |
| Dữ liệu mẫu | User và Item; chưa có các bảng nghiệp vụ AOI trong database thực tế (chỉ có bản nháp DBML) |
| Công cụ | uv/uv.lock cho Python; Bun/bun.lock cho frontend |
| Triển khai | Docker Compose + Traefik; build frontend rồi phục vụ qua FastAPI |
| Kiểm thử | Pytest backend, Playwright frontend, các workflow CI của upstream |
| Health check | `GET /api/v1/utils/health-check/` trả `true`; không truy vấn PostgreSQL |

- `backend/app/models.py` đang gộp model/schema, `backend/app/crud.py` chứa CRUD; routes ở `backend/app/api/routes/`.
- Chưa thống nhất thay SQLModel bằng SQLAlchemy trực tiếp hoặc refactor toàn bộ template.
- Không thêm `requirements.txt` hay đổi package manager chỉ vì đề xuất cũ trước khi dùng template; đánh giá theo cấu trúc thực tế và xin duyệt.
- Việc đã clone/chưa có diff code không phải bằng chứng app, database hoặc test chạy thành công.
- Frontend có thêm prototype giao diện luồng Candidate vào phỏng vấn (các route `/prototype/*` và `frontend/src/components/Prototype/`), dùng dữ liệu giả, không gọi backend. Đây chưa phải nghiệp vụ AOI hoàn chỉnh; mục đích và phạm vi MVP chưa được người dùng xác nhận. Chi tiết và trạng thái Git xem handoff.md.

## 4. Bản đồ thư mục

- `backend/`, `frontend/`: source ứng dụng và test tương ứng. `frontend/src/routes/prototype*` và `frontend/src/components/Prototype/` là phần prototype giao diện.
- `packages/react-email/`: template email dùng chung.
- `scripts/`: script của template.
- `.github/`: CI/CD đã có; chưa phải cấu hình deploy AOI đã chốt.
- `.agents/` và `.claude/`: skills/hỗ trợ riêng của công cụ đã có trong template; giữ nguyên.
- `control/`: kit được copy nguyên cấu trúc, dùng chung cho toàn AOI; các role là playbook, không tự tạo nhiều agent.
- `control/entries/project-context.md`: thông tin lâu dài và các quyết định.
- `control/entries/handoff.md`: trạng thái mới nhất, kiểm tra thực tế, bước tiếp theo.
- `docs/`: bản copy tài liệu AOI lấy ngày 09/11, được ignore bởi `/docs/`, **đã cũ**. Thiếu các file mới của repo tài liệu (xem mục 5). Khi cần tài liệu, đọc `../AOI - AI Online Interview Platform/docs/`. Bản clone mới từ GitHub sẽ không có thư mục này; hỏi người dùng khi cần tài liệu còn thiếu.

## 5. Tài liệu và các điểm cần làm rõ

Đường dẫn bên dưới tính từ root repo tài liệu `AOI - AI Online Interview Platform/` (bản mới nhất):

- File chỉ có ở repo tài liệu, tạo ngày 15/11/2026 và chưa có trong `aoi-platform/docs/`: `docs/AOI-architecture-mvp-v2-details.md`, `docs/AOI-system-architecture-mvp-v2.drawio`, `docs/AOI-database-draft-v0.2.dbml`, `docs/AOI-database-design-description-v0.2.md`. Có thêm `docs/AOI-database-design-description-v0.1.md` (09/11). Chưa đọc nội dung các bản v2/v0.2; các mô tả khác biệt bên dưới viết theo bản v0.1 và kiến trúc cũ, cần đối chiếu lại.

- `docs/AOI-case-study.md`: đề bài gốc.
- `docs/basic-project-requirements.md`: tổng hợp yêu cầu; có yêu cầu Router–Schema–Model–Service–Repository và Dependency Injection.
- `docs/business-rules-and-flows.md`, `docs/uc-description.md`: quy tắc/luồng nghiệp vụ và use case.
- `docs/02-architecture-mvp.md`: phương án kiến trúc được ghi trong tài liệu ngày 03/11/2026.
- `docs/AOI-database-draft-v0.1.dbml`: bản nháp PostgreSQL ngày 09/11/2026, 19 bảng lõi; tài liệu để review, không phải migration đã triển khai.
- Các sơ đồ PDF, drawio và PNG trong `docs/` là tham chiếu thiết kế.

Các tài liệu đang có khác biệt. Không tự chọn một bản làm quyết định cuối:
- Kiến trúc cũ ghi Vbee STT/TTS qua API, Gemini, Redis, RabbitMQ/Celery và shared audio storage.
- DBML mới ghi ViStreamASR self-hosted và TTS self-hosted chưa chọn model.
- Kiến trúc cũ có candidate xem nhận xét/Q&A AI; tài liệu business và DBML giới hạn báo cáo AI/điểm/chat HR–AI cho HR, candidate chat với HR.
- DBML ghi candidate đăng nhập đúng tài khoản được mời, HR cấp lượt, khóa cấu hình lúc lượt đầu bắt đầu, và tổng điểm 0–10. Một số quy tắc ở phần “Assumptions to review”; không biến tất cả thành quyết định mới của người dùng.
- CV và ngân hàng câu hỏi có trong đề bài nhưng DBML ghi sẽ bàn thêm nếu đưa vào MVP.
- Trước khi triển khai phần liên quan, đối chiếu tài liệu và xác nhận điểm chưa rõ; không tự sửa tài liệu thiết kế trong task khác.

## 6. Task backend đang hướng tới

Task ban đầu: “Backend Project Initialization”.

Tiêu chí mong muốn:
1. FastAPI chạy được.
2. Source phân lớp Router, Schema, Model, Service, Repository.
3. Kết nối PostgreSQL được xác minh bằng truy vấn thực tế.
4. Có cấu hình môi trường và `.env.example` an toàn để đưa vào Git.
5. Có API health check.

Hiện người dùng đang chuẩn bị repo/context trên nền template; chưa duyệt thay code để hoàn tất các tiêu chí trên. Cây backend tự dựng ở trao đổi trước chỉ là đề xuất, chưa được chốt và không dùng để ghi đè template.

## 7. Những đề xuất chưa được phép thực hiện

- Chạy template, cài dependency, khởi tạo database hoặc áp dụng migration.
- Thay giá trị bí mật local, cài dependency hoặc khởi động dịch vụ. Việc tạo examples và bỏ Git tracking đã được duyệt/thực hiện trong task environment; không bao gồm đổi credentials local.
- Thực sự triển khai qua FastAPI Cloud hoặc Docker Compose. Đổi nhánh và chuyển deploy.yml sang thủ công đã được duyệt trong task hiện tại; không cấp phép chạy deploy.
- Đổi README/tên hiển thị/branding thành AOI, gỡ Items mẫu.
- Refactor phân lớp, bổ sung phân quyền, bảng AOI, WebSocket, AI hoặc worker.
- Tạo thêm file hướng dẫn ở root ngoài `CLAUDE.md` đã duyệt, chép kit vào `.agents/`/`.claude/`, chạy installer, commit/push/merge/tag/deploy.

## 8. Tiếp tục bằng account hoặc công cụ khác

Mở root project và gửi:

> Đọc control/AGENTS.md, control/entries/project-context.md và control/entries/handoff.md trước. Kiểm tra hiện trạng source rồi tóm tắt task, quyết định đã chốt và bước tiếp theo. Không chỉnh sửa hoặc chạy lệnh thay đổi trạng thái khi chưa hỏi và được tôi đồng ý.

Đây là cách yêu cầu đọc trực tiếp; không giả định chỉ copy `control/` là mọi công cụ tự nạp nó. Kiểm tra source thực tế vì context có thể cũ. Khi thiếu tài liệu, không suy đoán hoặc dựa vào lịch sử chat không có sẵn.

## Environment đã được xử lý

- Git dùng `.env.example` và `frontend/.env.example` làm cấu hình mẫu; mọi credential trong examples là public placeholder.
- `.env`, `.env.*` bị ignore ở mọi cấp; `!.env.example` cho phép đưa mẫu vào Git.
- Hai file local `.env` và `frontend/.env` đã bỏ tracking bằng `git rm --cached`, vẫn được giữ nguyên trên máy. Staged deletion không phải xóa file local.
- Không chép giá trị bí mật từ local vào example. Chưa đổi mật khẩu/key hoặc viết lại lịch sử Git.
- `development.md` có cách tạo file local từ example, không ghi đè file đã tồn tại. Backend local dùng localhost; Compose cấp hostname dịch vụ.
- CI backend/Compose/Playwright/pre-commit tạo environment kiểm thử từ examples.
- Clone trên máy khác cần tạo file local từ example rồi điền cấu hình riêng. Chưa có xác nhận app hoặc database chạy thành công.

## Nhánh chính, deploy và dependency

- Nhánh chính hiện tại là main trên local và GitHub (nhatnhm1405/aoi-platform); default branch là main, upstream origin/main và origin/HEAD -> origin/main. Các PR Dependabot đang mở target main.
- Mô hình nhánh (người dùng chốt 15/11/2026): `main` (production), `staging`, `develop`, `feature/*` tách từ `develop`, `hotfix/*` tách từ `main`. Không commit trực tiếp lên `main`/`staging`/`develop`. Thứ tự: `develop` -> `staging` -> `main`; chưa chốt dùng PR hay merge trực tiếp. Chi tiết ở `control/rules/git.md`.
- `develop` và `staging` được tạo từ `main` tại `bd4940c` và đã push lên GitHub ngày 15/11.
- CI: filter `push` của playwright, test-backend, test-docker-compose, zizmor và filter `pull_request_target` của guard-dependencies gồm `main`, `staging`, `develop`; deploy.yml chỉ có workflow_dispatch. deployment.md ghi cách chạy deploy thủ công.
- Việc đổi branch không tự commit/push các sửa đổi source/config. Phải xin phép trước khi xuất bản các file local.
- Docker Compose deploy workflow đã chạy thủ công từ template và chưa được chạy/cấu hình runner trong task này.
- Chưa cập nhật dependency hoặc merge các PR Dependabot. PR frontend có TypeScript 6 -> 7 và resolver 6 -> 7; cần đánh giá tương thích riêng.
- Dependabot Alerts API trả 403 với thông báo alerts đang tắt; không kết luận không có lỗ hổng. Chưa bật tính năng hoặc thay quyền.
