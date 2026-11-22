# AOI — Handoff

Cập nhật: 22/11/2026 (Asia/Saigon).
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài. File này chỉ giữ trạng thái mới nhất và bước tiếp theo, không phải lịch sử chat.
Cấu trúc: mục 1–2 và 5–6 dùng chung; mục 3 là Frontend; mục 4 là Backend.

## 1. Trạng thái nhánh (kiểm tra 22/11)

| Nhánh | Commit | Ghi chú |
|---|---|---|
| `main` | `bd4940c` | Production. 3 commit 15/11 đi thẳng vào đây, trước khi có mô hình nhánh. |
| `staging` | `bd4940c` | Tạo từ `main`, chưa promote gì. |
| `develop` | `3a217da` | Default branch trên GitHub. Đã merge (trên GitHub) PR #6 (#5 Sprint 0), #29, #40, #42, #43 (#7 phân lớp), #44, #45 (#8 DB v0.2), #46 (#9 đổi tên AOI), #47 (handoff sau #9), #48 (handoff trước #10), #49 (#10 AI adapter, merge 22/11). Trước Sprint 0 các nhánh setup merge ở local. |
| `feature/branching-setup`, `feature/ignore-launch-json`, `feature/update-handoff`, `feature/handoff-fe-be-sections`, `feature/5-sprint0-setup`, `feature/handoff-mvp-scope`, `feature/7-backend-layering`, `feature/8-db-v02-models`, `feature/9-rename-aoi`, `chore/handoff-after-9`, `chore/handoff-before-10`, `feature/10-ai-adapter` | | Đã merge. **Không xóa nhánh nào** (người dùng chốt 16/11). Các nhánh handoff dùng tiền tố `chore/`, khác mô hình `feature/*` trong `rules/git.md`; chưa chốt có ghi vào quy tắc không. |

- Local còn `stash@{0}` ("handoff mvp scope", tạo trên `feature/5-sprint0-setup`); nội dung có vẻ đã nằm trong `9f65e19`, chưa xóa.

- Mô hình nhánh và quy tắc: `control/rules/git.md`. Không commit trực tiếp lên `main`/`staging`/`develop`; mọi việc làm trên `feature/*` hoặc `hotfix/*`, mỗi lần tạo nhánh, merge, push đều xin duyệt.
- Lịch sử 15/11 trên `main`: bỏ tracking 2 `.env` và thêm `.env.example` (placeholder); CI dùng `main`, deploy chỉ chạy thủ công; prototype frontend; control kit và `CLAUDE.md`.
- Trên `develop` thêm: CI chạy trên cả `staging`/`develop`; mô hình nhánh trong `rules/git.md` và project context; `biome-ignore` cho 3 `!important` reduced-motion trong `index.css`; pin hash action, giới hạn quyền, tắt persist-credentials trong `control/.github/workflows/validate-control.yml`; ignore `.claude/launch.json`.

### Sprint 0 (16/11, issue #5)

- Quy trình: 1 issue = 1 nhánh `feature/<số issue>-<tên>` = 1 PR vào `develop` có `Closes #N`. Người dùng review và merge trên GitHub. Từ Sprint 0 trở đi không merge ở local nữa.
- GitHub đã tạo: labels `type:feature|bug|chore|docs|spike`, `area:backend|frontend|ai|db|infra`; milestones M0 Setup, M1 Auth and roles, M2 HR console, M3 Candidate interview room, M4 AI evaluation and results, M5 Release; issue #5 trên board `aoi-project` (Priority, Size, Status là field của board).
- Trong PR: issue template (feature, bug), PR template; xóa workflow chỉ dành cho template (add-to-project, issue-manager, bump-pre-commit-hooks, smokeshow, prepare-release, create-draft-release cùng config pr-submit, latest-changes); sửa Playwright CI; hook `scripts/hooks/pre-commit` chặn commit trên `main`/`staging`/`develop` (đã cài vào `.git/hooks/` máy này, đã thử chặn trên `develop`).
- Repo private gói free nên không bật được branch protection (API 403); hook local là lớp chặn duy nhất.

## 2. CI thực tế trên GitHub

- `main` (`bd4940c`): Test Backend, Test Docker Compose pass; Zizmor và pre-commit fail do `validate-control.yml` (đã sửa trên `develop`); Playwright fail.
- `develop` (`151f4b1`, sau merge #47, kiểm tra 16/11 bằng `gh run list`): Zizmor, Test Backend, Test Docker Compose, Conflict detector, Playwright đều pass.
- PR #46 (#9): toàn bộ check pass, gồm pre-commit, Test Backend, Docker Compose, Playwright (4 shard), Zizmor.
- PR #49 (#10, 22/11): 15/15 check pass trên commit cuối `fbc00d2`. Chưa xem CI của `develop` sau merge (`3a217da`).
- Lỗi Playwright cũ (repo private, `dorny/paths-filter` không fetch được) đã sửa trong Sprint 0: job `changes` checkout `fetch-depth: 0`, `base: github.ref_name`, thêm quyền `pull-requests: read`.
- Chưa có lần chạy pre-commit trên `develop` để xác nhận đã xanh (workflow này chạy theo pull request).

## 3. Frontend

### 3.1 Hiện trạng

- Stack: React 19, TypeScript, Vite, TanStack Router/Query, Tailwind v4, Radix/shadcn, bun. Client API sinh bằng `@hey-api/openapi-ts`.
- Phần template: login/signup/recover/reset password, `_layout` (index, admin, settings; Items đã gỡ ở #8) cần đăng nhập. Chưa có phân quyền HR/Candidate. Test Playwright trong `frontend/tests/` đều của template, chưa có test cho prototype. Signup và recover password vẫn còn dù API spec đã bỏ; để M1.
- Đổi tên AOI (issue #9, PR #46, merge 16/11): tiêu đề HTML "AOI - AI Online Interview Platform", tiêu đề trang `... - AOI`, footer `AOI - {năm}` (bỏ 3 link mạng xã hội của FastAPI), alt logo "AOI", bỏ link icon `/vite.svg` không tồn tại. Backend/email không sửa vì đã lấy tên từ `PROJECT_NAME`.
- Còn lại sau #9, người dùng duyệt để ngoài phạm vi, **chưa tạo issue**: ảnh logo FastAPI (`public/assets/images/fastapi-*.svg`) và `favicon.png`; tên template trong `README.md`, `frontend/README.md`, `backend/README.md`, `development.md`, `deployment*.md`, `.vscode/launch.json`. `react-icons` không còn được import nhưng vẫn trong `package.json`.
- Phần AOI duy nhất là prototype Candidate (3.2). Chưa có console HR/Admin.

### 3.2 Prototype Candidate

- Mock giao diện luồng Candidate vào phỏng vấn, dữ liệu giả, không gọi backend. Mục đích suy ra từ code; phiên làm prototype không để lại handoff.
- File: `frontend/src/routes/prototype.tsx`, `frontend/src/routes/prototype/{index,join.$token,confirm,check,interview,complete}.tsx`, `frontend/src/components/Prototype/{mock.ts,parts.tsx,VoiceOrb.tsx}`; token màu và keyframes trong `index.css`.
- Luồng: `/prototype` → `/prototype/join/demo` → `confirm` → `check` → `interview` → `complete`. Token `demo` hợp lệ, `expired` hết hạn, khác là không hợp lệ.
- Giới hạn: "ghi âm" chỉ là timer, transcript và câu hỏi là giả; state phỏng vấn chỉ trong `useState`, reload ở `interview` quay về câu 1.

### 3.3 Đã kiểm tra

- Tĩnh: `bunx tsc -p tsconfig.build.json --noEmit` pass; `bunx biome check` (không `--write`) trên file prototype và `index.css` sạch.
- Biome toàn frontend trên Windows báo 66 lỗi format, tất cả do CRLF (`core.autocrlf=true`); blob trong Git là LF.
- Kiểm tra 16/11 (nhánh `develop`, `bun run build` và `bun run dev`, Browser pane của Claude):
  - `bun run build` (`tsc` + `vite build`) pass, 1,24 giây.
  - Dev server localhost:5173: `/prototype` chuyển đúng sang `join/demo`; `join/expired` và `join/xyz` hiện đúng thông báo; `confirm`, `complete` hiện đúng.
  - `check`: khi camera/mic bị chặn, ba dòng thiết bị hiện và có nút Retry.
  - `interview`: chạy hết câu 1 (Answer → Stop → transcript → Submit → câu 2), đồng hồ và tiến độ cập nhật.
  - Console không có lỗi.
- Nhánh `feature/9-rename-aoi` (16/11, nay trong `develop`): `tsc -p tsconfig.build.json --noEmit`, `vite build` pass; `biome check` trên file đã sửa sạch; sinh lại client (`openapi.json` từ backend trong Docker uv image, rồi `openapi-ts`) không đổi nội dung; grep "FastAPI Template"/"Full Stack FastAPI" trong `frontend/src` và `index.html` không còn. Dev server: `/login` tiêu đề "Log In - AOI", footer "AOI - 2026"; `/signup` "Sign Up - AOI"; console không lỗi. Trang trong `_layout` chưa xem vì backend không chạy.

### 3.4 Chưa xác minh

- Camera/mic thật (Browser pane chặn): preview camera, thanh mức mic, nút Start interview khi thiết bị OK.
- Chế độ Text của `interview`, vòng đủ 8 câu rồi sang `complete`, giao diện mobile.
- Test Playwright; chưa có test cho prototype.

### 3.5 Bước tiếp theo (Frontend)

- Đề xuất issue cho logo/favicon AOI và cho tài liệu còn tên template (mục 3.1); chỉ tạo khi người dùng đồng ý.
- Hỏi người dùng mục đích prototype và có thuộc phạm vi MVP không.
- Thử `/prototype/check` và chế độ Text trên Chrome thật để hoàn tất kiểm tra prototype.

## 4. Backend

### 4.1 Hiện trạng

- Chưa có nghiệp vụ AOI ở backend; vẫn là code template `fastapi/full-stack-fastapi-template`, đã phân lớp (nhánh `feature/7-backend-layering`, giữ lại, không xóa) (issue #7, PR #43, CI pass hết, người dùng đã merge vào `develop` 16/11 ở `8ac846b`; issue đã đóng).
- Stack: Python >=3.14, FastAPI, SQLModel (giữ, người dùng chốt 16/11), Psycopg, PostgreSQL, Alembic (`backend/app/alembic/`), uv.
- Phân lớp (quy ước ở `backend/README.md`): `api/routes/` (router), `schemas/`, `models/`, `services/`, `repositories/`; DI nối trong `api/deps.py` (Session → Repository → Service). `models.py` và `crud.py` đã bỏ. Repository dùng `list_page` (không đặt tên `list` vì che kiểu `list[...]` trong class, `ty` báo lỗi). Service raise `HTTPException` trực tiếp.
- Issue #8 (nhánh `feature/8-db-v02-models`, PR #45, người dùng merge vào `develop` 16/11 ở `b673907`; issue đã đóng): 10 bảng và 9 enum DB v0.2 là model SQLModel (`models/`, mixin audit ở `models/base.py`, enum ở `models/enums.py`); một migration `0001` thay 5 migration của template (DB local cũ phải tạo lại). Template Items đã gỡ cả backend và frontend (chuyển từ #9 sang #8, người dùng duyệt 16/11; đã sửa tiêu chí và comment trên issue).
- `users` theo DB v0.2 (`password_hash`, `role` admin/hr, audit, unique `lower(email)` cho dòng chưa xóa). API user vẫn giữ `is_superuser`/`is_active`: `is_superuser` = `role == admin`, `is_active` = `deleted_at IS NULL`; xóa user là xóa mềm; `full_name` bỏ trống thì lấy email. Viết lại API theo `role` để sang M1. Chưa có phân quyền Admin/HR/Candidate thật.
- Health check: `GET /api/v1/utils/health-check/` chạy `SELECT 1`, trả 200 `{"status": "ok", "database": "ok"}` hoặc 503 `{"status": "error", "database": "unavailable"}` (body 503 là đề xuất của agent, spec chưa quy định).
- Issue #10 (nhánh `feature/10-ai-adapter`, PR #49, người dùng merge vào `develop` 22/11 ở `3a217da`): lớp AI services ở `backend/app/services/ai/`, là chỗ duy nhất gọi Gemini.
  - Interface `AIService` gồm `transcribe` (STT), `synthesize_speech` (TTS), `suggest_questions` (từ JD, UC-09), `rephrase_question`, `decide_follow_up`, `evaluate`. Hai lỗi để service khác bắt: `AIUnavailableError`, `AIInvalidResponseError`. Việc đổi sang mã HTTP 502 (`AI_UNAVAILABLE`, `STT_UNAVAILABLE`, `TTS_UNAVAILABLE`) để cho các issue endpoint.
  - `GeminiAIService` (SDK `google-genai` 1.75.0): key chỉ từ settings (`SecretStr`); timeout mỗi lần gọi `AI_TIMEOUT_SECONDS` (20); thử lại `AI_MAX_RETRIES` (2) chỉ khi 5xx, 429, lỗi mạng hoặc timeout; LLM trả JSON có kiểm tra cấu trúc; TTS một giọng `Kore`, PCM bọc thành WAV; mỗi lần gọi ghi log độ trễ và số token, không ghi nội dung.
  - Model mặc định chốt sau spike: `gemini-3.5-flash-lite` (STT/LLM), `gemini-3.8-flash-lite-tts` (TTS). `gemini-2.5-flash` trả 404 với key mới.
  - `FakeAIService` là mặc định (`AI_PROVIDER=fake`), không cần mạng; mọi test dùng bản này. `AIServiceDep` ở `api/deps.py`; chưa endpoint nào dùng.
  - Cách hiểu "sinh câu hỏi" gồm diễn đạt lại câu gốc và đề xuất câu từ JD (ghi ở mục Deviations của PR).

### 4.2 Task đang hướng tới

- "Backend Project Initialization" đã đạt đủ 5 tiêu chí qua #7 và việc environment 15/11 (xem `project-context.md` mục 6 và mục 4.3 dưới đây).
- M0 đã xong code (#7, #8, #9, #10). Tiếp theo: issue con demo giọng nói để đo thực tế (mục 4.5, chưa tạo), rồi M1 Auth and roles.

### 4.3 Đã kiểm tra

- CI trên `develop` (`151f4b1`): Test Backend pass (xem mục 2).
- Nhánh `feature/7-backend-layering` (16/11, nay đã trong `develop`), chạy trong Docker (`ghcr.io/astral-sh/uv:python3.14-bookworm` nối vào PostgreSQL 18 của compose, không cài uv lên máy): `alembic upgrade head` + `initial_data` chạy được; `pytest tests/` 60 passed (gồm 2 test health check mới); `ruff check`, `ruff format --check`, `mypy backend/app`, `ty check backend/app` sạch; `alembic check` không phát hiện thay đổi bảng; `bunx tsc -p tsconfig.build.json --noEmit` pass sau khi sinh lại client.
- Bật API thật (`fastapi run`, cổng 8000): `/docs` mở được; health check 200 khi DB chạy, 503 khi dừng DB, về 200 khi bật lại DB mà không restart API. Đăng nhập và các endpoint khác chưa thử tay trên Swagger; chỉ có pytest bao phủ.
- Nhánh `feature/8-db-v02-models` (16/11), chạy trong Docker (uv image + PostgreSQL 18 riêng, mạng riêng, không đụng volume compose): `alembic upgrade head` → 11 bảng (10 + `alembic_version`) và 9 enum; `alembic check` không còn thay đổi; `downgrade base` còn 1 bảng và 0 enum; upgrade lại được; `pytest tests/` 54 passed (gồm test mới `tests/models/test_db_v02_models.py`: 1 dòng mỗi bảng, unique (email, position), tái dùng email sau xóa mềm, CHECK của phiên, unique email của user); `ruff check`, `ruff format --check`, `mypy app tests`, `ty check app` sạch; `bun run generate-client` và `bun run build` pass. Chưa chạy Playwright và `docker compose` đầy đủ ở local (CI trên PR sẽ chạy).
- CI trên PR #43: toàn bộ pass, gồm pre-commit (sau khi sửa lỗi `ty` bằng commit `843ea6c`), Test Backend, Docker Compose, Playwright, Zizmor.
- Nhánh `feature/10-ai-adapter` (22/11), chạy trong Docker (uv image + PostgreSQL 18 tạm trên mạng riêng, đã xóa sau khi chạy): `prestart.sh` chạy được; `pytest tests/` 94 passed, coverage tổng 95%, phần AI 100%; `scripts/lint.sh` và `mypy app tests` sạch; `alembic check` không có thay đổi. Test Gemini dùng client giả lập, không gọi mạng.
- Spike #10 (22/11, gọi Gemini thật bằng key gói miễn phí, dữ liệu tiếng Việt giả; script một lần, không commit; ghi chú đầy đủ ở comment trên issue #10):
  - Cặp `gemini-3.5-flash-lite` + `gemini-3.8-flash-lite-tts` chạy được cả 6 việc. Cặp `gemini-3.8-flash` + `gemini-3.8-flash-tts`: TTS chạy, mọi lần gọi chữ lỗi 503/504/429.
  - Độ trễ (đã chạy nóng): diễn đạt lại 0,7–0,9 giây; TTS 2,8–4,2 giây cho khoảng 5,5 giây audio; STT 4,8–9,2 giây cho 10,9 giây audio; quyết định hỏi thêm 1,1–1,2 giây; chấm 5 lượt 1,5 giây; đề xuất 5 câu 3,3 giây. Lần gọi đầu khoảng 8 giây. Một lần "gửi câu trả lời" khoảng 6–11 giây.
  - STT tiếng Việt giống bản gốc 97,8–99,4% (sai thuật ngữ và dấu: "PostgreSQL" → "Postgre", "bảng" → "bằng").
  - Chi phí gói trả phí: một lượt khoảng 0,0013 USD (TTS khoảng 65%), một buổi khoảng 12 lượt cộng chấm điểm khoảng 0,016 USD; từ 01/01/2027 giá TTS gấp đôi, khoảng 0,026 USD mỗi buổi. Gói miễn phí: Google dùng dữ liệu để cải thiện sản phẩm.

### 4.4 Chưa xác minh hoặc chưa làm

- uv chưa có trên máy; chưa cài dependency Python.
- Phạm vi MVP đã chốt trong repo tài liệu (xem mục 4.6): DB v0.2, kiến trúc v2 (REST, không WebSocket, Gemini cho STT/LLM/TTS, BackgroundTasks, không lưu audio), MoSCoW cho UC, API spec v0.1. Các điểm cũ (Vbee, ViStreamASR, candidate xem báo cáo AI) không còn áp dụng.
- Đã có bảng DB v0.2 (#8) và lớp AI services (#10) nhưng chưa có API nghiệp vụ, phân quyền hay tác vụ nền.
- Chưa đo với giọng nói thật hay câu trả lời dài (1–2 phút); thời gian STT tăng theo độ dài audio.
- Timeout và số lần thử lại chưa chốt. Với 20 giây và 2 lần, một lần gọi lỗi có thể chờ khoảng 61 giây; một lần "gửi câu trả lời" (3 lần gọi nối tiếp) khi Gemini trục trặc có thể tới khoảng 130 giây, vượt mức "khoảng 15 giây" của API spec.

### 4.5 Bước tiếp theo (Backend)

- Code theo `AOI-api-spec-v0.1.md` và DB v0.2. M0 (#7, #8, #9, #10) đã merge.
- **Issue con demo giọng nói (người dùng muốn làm 22/11, mới là bản nháp, chưa tạo trên GitHub):** "Spike: AI voice demo to measure real interview latency", nhãn `type:spike`, `area:ai`, `area:frontend`, milestone M0, liên quan #10. Nội dung:
  - Endpoint demo chỉ bật khi `FASTAPI_ENV=development`: nhận audio, trả transcript, câu hỏi thêm hoặc câu tiếp, và thời gian từng bước.
  - Trang demo dựa trên `/prototype/interview`: thu micro thật, phát TTS thật, hiện thời gian.
  - Thử câu trả lời khoảng 10 giây, 1 phút, 2 phút và lúc Gemini lỗi; ghi kết quả lên issue, rồi chốt timeout và số lần thử lại cho từng loại việc.
  - Ngoài phạm vi: phiên thật, DB, đăng nhập.
  - Lưu ý: giọng thật gửi lên Gemini gói miễn phí, Google có thể dùng; endpoint demo không có trong API spec.
  - Còn chờ người dùng duyệt nội dung và mức Priority trên board trước khi tạo.
- Đề xuất của agent, chưa chốt: timeout và số lần thử lại riêng cho từng loại việc (STT lâu hơn vì phụ thuộc độ dài audio; diễn đạt lại và hỏi thêm ngắn hơn vì có dự phòng dùng câu gốc; chấm điểm chạy nền giữ dài). Con số chốt sau issue con.
- Trước khi dùng với ứng viên thật: chuyển key sang gói trả phí (quyền riêng tư, hạn mức).
- Mỗi issue một nhánh `feature/<số>-<tên>` từ `develop`, xin duyệt trước khi tạo nhánh và code.

### 4.6 Tài liệu phạm vi MVP (repo tài liệu, cập nhật 16/11)

Từ 16/11 bộ tài liệu MVP nằm trong `AOI - AI Online Interview Platform/docs/aoi-spec-v2/` (repo Git local, chưa commit, không có remote). Các file cũ hơn vẫn ở `docs/`.

- **Mới `AOI-api-spec-v0.1.md` (16/11):** đặc tả API MVP: quy ước (JWT cho Admin/HR, header `X-Session-Token` cho candidate, lỗi theo `code`), ma trận quyền (Admin quản lý tài khoản và chỉ đọc nghiệp vụ, HR toàn quyền nghiệp vụ), endpoint gắn MoSCoW và số issue, luồng candidate theo lượt, kết thúc phiên (kiểm tra trễ + vòng lặp `asyncio` 60 giây), đánh giá nền, mã lỗi. Không cần thêm bảng/cột ngoài DB v0.2.
- **Quyết định người dùng chốt 16/11 khi viết spec:** DB v0.2 là nguồn đúng khi mâu thuẫn; bỏ endpoint candidate tự kết thúc sớm; bỏ đăng ký công khai và quên mật khẩu; phiên không có câu trả lời thì không tạo `evaluations`; 12 quy tắc ở mục 7 của spec (vị trí `closed` chặn thêm ứng viên/phiên, chặn xóa khi đang dùng, `question_count` ≤ số câu đã chọn, chỉ kết luận phiên `completed`, ân hạn 30 giây sau `ends_at` cho lượt đang mở, khởi động lại thì đánh giá `processing` chuyển `failed`...).
- **`business-rules-and-flows.md`:** chuyển từ `docs/` vào `aoi-spec-v2/`; thêm ghi chú đầu file rằng đây là nghiệp vụ đầy đủ, phạm vi MVP xem MoSCoW mục 5 và API spec mục 7. Thân bài giữ nguyên. Đã sửa link tương đối trong file và trong `docs/use-case-diagrams-agent-prompt.md`.

- **Mới `AOI-use-case-moscow.md`:** MoSCoW cho UC-01..38, căn cứ DB v0.2 và kiến trúc v2. Kết quả: 18 Must, 12 Should, 3 Could, 1 Won't (UC-24 lịch sử kết luận); UC-01, 03, 38 gộp vào UC khác, UC-37 là yêu cầu chung. Mục 5 liệt kê 14 quy tắc trong `business-rules-and-flows.md` bị cắt khỏi MVP (lần ứng tuyển, lý do hủy, lý do kết thúc, sự cố phiên, "Không đủ dữ liệu", lịch sử kết luận...).
- **`uc-description.md`:** thêm cột MoSCoW; viết lại mô tả 28 UC cho khớp MVP (tên UC và cột Quan hệ giữ nguyên). Sơ đồ `AOI-use-cases.drawio` chưa cập nhật theo.
- **`AOI-architecture-mvp-v2-details.md`:** viết lại theo nhãn sơ đồ v2 và DB v0.2: `interview_turns` là checkpoint, trạng thái đánh giá trong `evaluations`, bỏ trạng thái "tạm dừng phiên", CV lưu trên volume của container backend.
- **`AOI-system-architecture-mvp-v2.drawio`:** thêm mũi tên Business APIs → AI services (cho UC-09). Đã kiểm tra XML hợp lệ, chưa mở bằng draw.io.
- Quy tắc thời gian: theo DB v0.2, đã bắt đầu trong khung giờ thì được làm đủ thời lượng (khác `business-rules-and-flows.md` mục 9).
- Đã chốt: LLM lỗi khi phỏng vấn thì bỏ câu hỏi thêm, dùng nguyên văn câu gốc (issue #24); khởi động lại thì đánh giá `processing` chuyển `failed` (API spec mục 7). Còn là đề xuất ghi trong tài liệu, chưa được người dùng xác nhận riêng: CV lưu trên volume backend; UC-09 xếp Should thay vì Must.
- `AOI-system-architecture-mvp-v2.drawio` có hai bản khác nhau: `docs/` (sửa 10:04) và `docs/aoi-spec-v2/` (09:36). Chưa chọn bản chính.
- 16/11: đã xóa bản copy `aoi-platform/docs/` (vào Thùng rác, không có file nào chỉ có ở đó); `project-context.md` mục 1, 4, 5 và `AGENTS.md` đã trỏ sang `aoi-spec-v2/` (trong nhánh `feature/7-backend-layering`).

## 5. Môi trường máy hiện tại

- Bun có trong PATH (`~/.bun/bin`), `frontend/node_modules` đã có. uv chưa có. Chưa cài Zizmor.
- Docker Desktop được bật 22/11 để chạy kiểm tra #10. Còn hai volume cache `aoi10-venv`, `aoi10-uvcache` (venv và cache của uv), xóa được bất cứ lúc nào; container và mạng tạm đã xóa.
- `.env` của checkout chính có `AI_PROVIDER=gemini` và `GEMINI_API_KEY` (gói miễn phí, người dùng tự thêm 22/11; agent không in hay chép giá trị). Chạy pytest local với file này thì test `test_tests_run_with_the_fake_provider` sẽ fail; khi test local đặt `AI_PROVIDER=fake`. CI không bị ảnh hưởng vì dùng `.env.example`.
- `.env`, `frontend/.env` local bị ignore, không nằm trong commit nào. `.env` trong commit đầu tiên chỉ có giá trị mặc định của template.
- Đã xóa `project/.claude/` (chỉ chứa `launch.json` do phiên frontend tạo, nằm ngoài repo).
- Repo tài liệu `AOI - AI Online Interview Platform/` cố ý chỉ để local; đã bỏ ignore `docs/` trong repo đó, chưa commit.
- Dev server frontend cổng 5173: 16/11 đã dừng bản chạy từ checkout chính và chạy lại từ worktree `.claude/worktrees/handoff-issue-9-3ddb15` (code #9), chạy nền theo phiên Claude, tắt khi phiên kết thúc.
- Worktree của Claude không có `node_modules`; khi kiểm tra frontend trong worktree đã dùng `node_modules` của checkout chính (`aoi-platform/node_modules`), không cài thêm.
- Kiểm tra 22/11: cổng 5173 không còn tiến trình listen.

## 6. Dependency (kiểm tra 09/11, chưa làm lại)

- PR Dependabot: #3 frontend (TypeScript 6 → 7, @hookform/resolvers 6 → 7, major), #2 GitHub Actions, #1 Docker Playwright 1.64.1 → 1.65.0, sau đó thêm #4 GitHub Actions. Đều target `main`. Kiểm tra 22/11: cả 4 PR ở trạng thái CLOSED, không merge; chưa rõ ai đóng, cũng chưa có PR Dependabot mới nhắm vào `develop`.
- Dependabot Alerts API trả 403 (alerts đang tắt); không kết luận được là không có lỗ hổng.
- Đề xuất (chưa duyệt): chạy ổn baseline trước, review từng PR, không merge nhóm major khi chưa kiểm tra tương thích.
- Chưa chạy deploy; deploy chỉ có trigger thủ công, chưa cấu hình runner/secrets.

## 7. Bước tiếp theo chung

- Hỏi người dùng: promote `develop` → `staging` → `main` dùng PR hay merge trực tiếp.
- Mọi thay đổi tuân thủ `control/AGENTS.md` và `control/rules/git.md`.

## 8. Prompt khi đổi account hoặc công cụ khác

> Đọc control/AGENTS.md và các file context/handoff trong control/entries/. Kiểm tra source và Git hiện tại, tóm tắt trạng thái và bước tiếp theo cho tôi. Không tạo, sửa, xóa file, cài đặt, khởi động dịch vụ, thay đổi Git hoặc triển khai khi chưa hỏi và được tôi đồng ý.
