# AOI — Handoff

Cập nhật: 29/12/2026 (Asia/Saigon), khi đang làm #108 (sao lưu và runbook, mục 13). M5 Release: #101 đến #104, #106 (workflow deploy, mục 12) và #107 (smoke test staging, mục 14) đã đóng; #105 (hạ tầng AWS, mục 11) xong staging, chưa có production. Bản 23/12 ghi #101 đến #106. Bản 18/12 sau PR #114 (`495a13d`) thêm #111 và kết quả spike #85. Bản trước nữa (15/12, sau #38) gộp #28, #30–#38.
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài. File này chỉ giữ trạng thái mới nhất và bước tiếp theo, không phải lịch sử chat.
Bản này **viết gọn lại** theo quy tắc trên: lịch sử chi tiết từng issue đến #27 (kết quả test, số đo AI, CI từng PR) nằm ở bản trước, xem `git show 8bf8fec:control/entries/handoff.md`, và trong mô tả PR tương ứng.
Cấu trúc: mục 1–2 và 5–6 dùng chung; mục 3 là Frontend; mục 4 là Backend; mục 7 đến 14 là M5 Release.

## 1. Trạng thái dự án và nhánh (kiểm tra 18/12, bổ sung 29/12)

- **Tính năng MVP đã xong**, thêm **#111: STT chính là Gemini Live qua WebSocket** (quyết định 18/12, xem `project-context.md`). Mọi UC Must/Should/Could trong `AOI-use-case-moscow.md` đã có issue và đóng; chỉ UC-24 (lịch sử kết luận) là Won't.
- Issue mở (29/12): chỉ còn issue **M5 Release**: #105 (còn production), #108 (sao lưu và runbook), #109 (release v1.0.0), #110 (tài liệu demo), #116 (VieNeu qua Cloudflare Tunnel khi demo, P1). Đã đóng: #101 đến #104, #106, #107; #115 (Google Cloud TTS) đóng not planned.
- Milestone: M0 13/13 (đã đóng), M1 4/4, M2 11/11, M3 13/13, M4 3/3, M5 7/12 (29/12, tính cả #115 đóng not planned). M1–M4 còn ở trạng thái open trên GitHub.

| Nhánh | Commit | Ghi chú |
|---|---|---|
| `main` | `bd4940c` | Production. Chưa promote lần nào từ 15/11. |
| `staging` | `913696a` | Đã promote từ `develop` qua PR #131 và #133 (29/12), đang chạy trên máy staging. Đi trước `main` 194 commit. |
| `develop` | `2ec0193` | Default branch. Đã merge đến PR #132 (29/12). |
| `feature/104-dependency-updates` | | #104, đã merge (PR #123, #124), issue đã đóng 23/12 (mục 10). |
| `feature/105-provision-aws` | `c02d62c` | #105, đã merge (PR #126). |
| `feature/105-production-t3-small` | `a3d19f3` | #105, đổi production sang `t3.small`, đã merge (PR #129). |
| `feature/106-deploy-workflow`, `feature/106-fix-rollback` | `342cdb2` | #106, đã merge (PR #130, #132). |
| `feature/108-runbook` | | #108, PR #134 (mở 29/12). |
| `feature/85-live-transcript-spike` | `42ed60d` | Spike #85, đã push, **không mở PR** (code Gemini Live đã chuyển vào #111). Tạo từ `a63aa30` (trước #25). Remote có thêm `spike/85-live-transcript` ở commit cũ `4d63a61` (tạo nhầm tên, người dùng giữ). |
| `chore/handoff-after-111` | `f9af95c` | Handoff sau #111, đã merge (PR #114). |
| `feature/102-production-config` | `f2e605d` | Đã merge (PR #120). Commit cuối `f2e605d` push sau khi merge nên không vào `develop`; nội dung đã ghi lại ở mục 7. |
| Các nhánh `feature/*`, `codex/*`, `chore/handoff-*`, `claude/*` cũ | | Đã merge. **Không xóa nhánh nào** (người dùng chốt 16/11). |

Đợt merge 23/12 (người dùng merge trên GitHub, CI đều pass):

| Issue | PR |
|---|---|
| #101 Quyết định, tên miền, duyệt thiết kế (tài liệu) | [#117](https://github.com/nhatnhm1405/aoi-platform/pull/117), [#118](https://github.com/nhatnhm1405/aoi-platform/pull/118), [#119](https://github.com/nhatnhm1405/aoi-platform/pull/119) |
| #102 Cấu hình production | [#120](https://github.com/nhatnhm1405/aoi-platform/pull/120) |
| #103 Logo AOI | [#121](https://github.com/nhatnhm1405/aoi-platform/pull/121), merge `7160785` |

Đợt merge 18/12 (người dùng merge trên GitHub):

| Issue | PR | Merge | Commit cuối nhánh | CI |
|---|---|---|---|---|
| Handoff sau #38 | [#100](https://github.com/nhatnhm1405/aoi-platform/pull/100) | `d5a99f9` (15/12) | `f0c8ee7` | |
| #111 Ghi quyết định Gemini Live vào `project-context.md` | [#112](https://github.com/nhatnhm1405/aoi-platform/pull/112) | `3a144fc` | `f646d42` | 8 pass, 2 skip |
| #111 Trả lời bằng giọng với Gemini Live qua WebSocket | [#113](https://github.com/nhatnhm1405/aoi-platform/pull/113) | `aa9628e` | `310a11a` | 13/13 pass |
| Handoff sau #111 | [#114](https://github.com/nhatnhm1405/aoi-platform/pull/114) | `495a13d` | `f9af95c` | |

Đợt merge 15/12 (mỗi PR 13/13 check pass trước khi merge):

| Issue | PR | Merge | Commit cuối nhánh |
|---|---|---|---|
| Handoff sau #27 | [#89](https://github.com/nhatnhm1405/aoi-platform/pull/89) | `c5fe304` | `8bf8fec` |
| #28 Kết quả và kết luận HR | [#90](https://github.com/nhatnhm1405/aoi-platform/pull/90) | `6c0a817` | `e408801` |
| #30 Khóa/khôi phục tài khoản | [#91](https://github.com/nhatnhm1405/aoi-platform/pull/91) | `2b91bc8` | `70e4310` |
| #31 Upload/xem CV | [#92](https://github.com/nhatnhm1405/aoi-platform/pull/92) | `68b3180` | `bb38849` |
| #32 Sinh lại đề xuất AI | [#93](https://github.com/nhatnhm1405/aoi-platform/pull/93) | `8d32644` | `d72d738` |
| #33 Sửa/hủy phiên trước khi bắt đầu | [#94](https://github.com/nhatnhm1405/aoi-platform/pull/94) | `1d365d1` | `4aa5bc5` |
| #34 Hướng dẫn khi thông tin sai | [#95](https://github.com/nhatnhm1405/aoi-platform/pull/95) | `ebcc5db` | `2e1dd2f` |
| #35 Kiểm tra camera | [#96](https://github.com/nhatnhm1405/aoi-platform/pull/96) | `d37575b` | `e9aff51` |
| #36 Tiếp tục phiên bị gián đoạn | [#97](https://github.com/nhatnhm1405/aoi-platform/pull/97) | `1808bce` | `ab65fba` |
| #37 Ghi âm lại câu trả lời | [#98](https://github.com/nhatnhm1405/aoi-platform/pull/98) | `bcb1614` | `9e87f0d` |
| #38 Sửa kết luận HR | [#99](https://github.com/nhatnhm1405/aoi-platform/pull/99) | `4ccbf72` | `ad39fda` |

- Cách làm đợt 15/12: Codex lập plan và code; phiên Claude review plan và diff (chỉ đọc), người dùng duyệt từng bước, tự commit/merge trên GitHub. Đợt 18/12 (#111): phiên Claude code, commit, push, mở PR khi người dùng duyệt; người dùng merge.
- PR mở ngoài tính năng (29/12): Dependabot #127, #128 (mục 12).
- Đặt tên issue theo `[<Field>] <nội dung>` (`Frontend`, `Backend`, `AI`, `DB`, `DevOps`, `QA`, `Docs`, `Fullstack`; người dùng chốt 18/12, `control/rules/git.md`). Issue cũ giữ tên.
- Mô hình nhánh: `control/rules/git.md`. Không commit trực tiếp lên `main`/`staging`/`develop`; mỗi lần tạo nhánh, commit, push, merge đều xin duyệt. Repo đang **public** (phát hiện 23/12), chưa bật branch protection; hook `scripts/hooks/pre-commit` là lớp chặn local.
- Local còn `stash@{0}` ("handoff mvp scope", có vẻ đã nằm trong `9f65e19`), chưa xóa.

## 2. CI

- PR #90–#99 và #113: mỗi PR **13/13 check pass** (pre-commit, Test Backend, Test Docker Compose, Zizmor, Conflict detector, bốn shard Playwright...). PR #112 (chỉ tài liệu): 8 pass, 2 skip.
- `develop` (kiểm tra 18/12): Playwright **pass** ở `4ccbf72`, `d5a99f9`, `3a144fc` (`bcb1614` từng fail, đã qua ở commit sau). Tại `aa9628e` và `495a13d`: Playwright, Test Backend, Test Docker Compose, Zizmor, Conflict detector đều **pass**.
- Chưa có CI nào chạy trên `staging`/`main` với code hiện tại (chưa promote). `main` tại `bd4940c` từng fail Zizmor/pre-commit/Playwright do workflow cũ (đã sửa trên `develop`).
- Đã biết, CI không bắt: `tsc --noEmit` trên toàn bộ `frontend` (gồm `tests/`) lỗi `.at()` ở `tests/sessions.spec.ts:259` vì `tsconfig.json` dùng lib `ES2020` (build dùng `tsconfig.build.json` nên vẫn pass); `mypy app tests` có 33 lỗi `no-untyped-def` trong `tests/api/routes/test_interview_flow.py` (CI chỉ chạy `mypy app`).

## 3. Frontend

### 3.1 Hiện trạng

- Stack: React 19, TypeScript, Vite, TanStack Router/Query, Tailwind v4, Radix/shadcn, bun; SDK sinh bằng `@hey-api/openapi-ts`. Playwright test trong `frontend/tests/`, chạy `chromium` (project firefox/webkit đang comment).
- HR/Admin console: đăng nhập theo vai trò (#12), quản lý tài khoản (#13, #30), Job Positions (#14), Candidates + CV (#15, #31), Question Bank + AI (#16, #17, #32), cấu hình/mở/sửa/hủy phiên (#18, #19, #33), danh sách phiên (#20), Dashboard/tìm kiếm (#21), kết quả và kết luận HR (#28, #38).
- Candidate `/join/$token`: các màn trạng thái (#22), xác nhận thông tin + hướng dẫn khi sai (#22, #34), kiểm tra thiết bị (#23, #35), phòng phỏng vấn voice/text với TTS (#25, #26), ghi âm lại (#37), tiếp tục phiên (#36), màn hoàn thành.
- Chi tiết các issue đến #27 xem bản handoff trước (mục đầu file).

Bổ sung #28, #30–#38:

- **#28** trang chi tiết phiên có transcript, điểm AI theo tiêu chí, nút Retry evaluation (HR, khi `failed`) và khối HR decision. Form kết luận chỉ hiện khi `hr_decision = pending`; ghi xong làm mới cache detail, sessions list, candidates, dashboard.
- **#30** `/admin` hiện cả tài khoản đã vô hiệu hóa (`include_deleted=true`, vẫn tối đa 200 dòng), nút Deactivate/Restore (`AccountStatusAction.tsx`). Admin không thấy menu thao tác trên chính tài khoản mình (tránh tự đặt lại mật khẩu không cần mật khẩu cũ).
- **#31** upload CV (PDF/DOCX) chỉ ở Candidate Details; xem CV là tải file, không xem trực tiếp.
- **#32** dialog sinh đề xuất AI có checkbox thay bản nháp AI cũ (`replace_drafts`).
- **#33** HR sửa cấu hình phiên `draft`/`open` và hủy phiên; phiên đang `open` khi sửa phải vẫn đủ điều kiện mở.
- **#34** màn xác nhận có nút "Something is wrong" mở dialog "Contact HR" (chỉ hướng dẫn, không gọi API, không có link email).
- **#35** `CameraCheck.tsx`, `useCameraCheck.ts`: chỉ hiện khi `require_camera === true`; xin quyền khi bấm "Enable camera" (`getUserMedia({video:true, audio:false})`); `permissions.query` chỉ để hiện nhãn. Không ghi, không gửi video; dừng track khi rời màn hoặc khi HR tắt cờ. `checkConnection` trả về session mới để Start quyết định theo `require_camera` mới nhất. Tiêu đề giữ "Microphone check" khi không yêu cầu camera, "Device check" khi có.
- **#36** khi `access_state = in_progress`: gọi `current-turn`, hiện màn "Interview in progress" (số câu đã trả lời, đồng hồ theo `server_time`/`ends_at`) và nút **Continue interview** (cần cú bấm để audio câu hỏi autoplay được sau reload). Thời gian ở màn chờ vẫn bị trừ; hết giờ trên màn chờ thì không vào phòng. 409 `SESSION_ENDED` → màn hoàn thành; `SESSION_NOT_AVAILABLE` → đọc lại session; nếu vẫn `in_progress` mà không còn lượt mở (trả lời trong ân hạn) thì hiện "Time is up, your interview is being finalized" và poll 5 giây. Start gặp `SESSION_ALREADY_STARTED` cũng đi qua màn này, giữ mode đã chọn.
- **#37** nút mic đổi nhãn "Re-record answer" khi đã có bản ghi; bấm thì bỏ bản cũ, ghi mới. Hết giờ (`remaining === 0`) thì khóa ghi lại và khóa chuyển Voice/Text nếu đã có bản ghi, chỉ còn Send. `STT_EMPTY` giữ Voice, xóa bản ghi, báo ghi lại; `STT_UNAVAILABLE` vẫn chuyển sang Text.
- **#38** HR thấy nút "Change decision" khi đã có kết luận; prefill chỉ lúc bấm nút (không theo `useEffect`, để refetch sau lỗi không xóa bản nháp). Save chỉ bật khi có thay đổi: `choice !== hr_decision || (note.trim() || null) !== (hr_note ?? null)`; xóa hết note gửi `null`. Dialog tách hai câu: đổi kết luận / chỉ sửa note, đều cảnh báo ghi đè và không hoàn tác. Admin chỉ xem. Luồng ghi lần đầu của #28 giữ nút "Submit decision".
- **#111** khi ghi âm, `lib/liveTranscript.ts` + `lib/pcmWorklet.ts` stream PCM 16 kHz qua WebSocket song song với bản WAV; `useAnswerRecorder.record({token, turnId})` có `liveText`, `liveState`, `liveResult()`. `InterviewRoom` hiện khung "Live transcript" (`aria-live`), Send gửi text đã ký qua `answerLiveText`; Live lỗi, không nghe được tiếng hoặc `TRANSCRIPT_INVALID` thì gửi WAV qua `answerVoice` như cũ. Ghi lại bỏ text cũ. URL WebSocket lấy từ `VITE_API_URL` (đổi sang ws/wss) hoặc origin.
- Prototype `/prototype/*` (mock + Live demo `/dev/ai/*`) vẫn giữ, không thuộc luồng thật.

### 3.2 Đã kiểm tra (theo báo cáo Codex, phiên Claude không chạy lại; diff đã được review)

- #34: Biome, build, Playwright join + interview-room 16/16, ảnh desktop/mobile.
- #35: Playwright camera 12/12 (micro/camera giả, `--use-fake-device-for-media-stream`), regression micro/join/interview 40/40, build, Biome; **camera vật lý**: preview chạy, vào phòng thì track `ended`. Chromium local 1228 thay vì 1248 (không tải bản mới).
- #36: Playwright 60 passed, backend regression 97 passed, build, Biome.
- #37: Playwright interview-answers/interview-room/join 37/37, build, Biome.
- #38: Playwright session-results 10 passed, build, Biome.
- #28, #30–#33: build, Biome và Playwright liên quan pass theo mô tả từng PR; CI PR 13/13.
- #111 (phiên Claude chạy): build, Biome sạch; Playwright có 5 test mới dùng `page.routeWebSocket` (live, ghi lại, 3 trường hợp dự phòng), 2 test backend thật đi qua `answer/live`; interview-answers + interview-room + microphone-check 41/41; cả bộ local 154/156 (`join.spec` lỗi chỉ trên dev server vì nút TanStack devtools; `camera-check` lỗi một lần khi chạy 4 worker, chạy riêng thì qua); CI 4 shard pass.
- **#111 thử thật 18/12 (người dùng, mic thật, Gemini thật, Docker local `aoi111`)**: một buổi 2 câu gốc + 4 câu hỏi thêm; 6/6 câu đi qua Gemini Live (30–45 giây, 180–444 ký tự), không lần nào dự phòng, không lỗi; thuật ngữ IT đúng (PostgreSQL, Docker Compose, Spring Boot, `pg_isready`, `depends_on`, EXPLAIN ANALYZE, K6); hỏi thêm, TTS Gemini, hoàn tất phiên, chấm điểm Gemini và trang kết quả HR đều chạy.

### 3.3 Chưa xác minh

- Mic vật lý + Gemini thật đã thử trên luồng Candidate (#111, mục 3.2) nhưng chỉ ở local, một người, Chromium. Test tự động vẫn dùng mic giả và `AI_PROVIDER=fake`.
- Resume (#36) chưa thử với backend + AI thật; chưa thử trên Firefox/Safari. Nhánh dự phòng WAV của #111 chỉ kiểm bằng test tự động.
- Chưa có lần chạy Playwright trên môi trường staging/deploy thật.

### 3.4 Bước tiếp theo (Frontend)

- Thử tay toàn luồng Candidate trên staging với mic/camera thật và AI thật (sau khi người dùng duyệt dùng key thật).
- Đề xuất, chưa tạo issue: sửa lỗi `.at()` (đổi lib `ES2022` hoặc dùng `.pop()`); đặt đoạn mô tả micro sát phần Micro khi có camera (#35); thêm test desktop cho camera; tài liệu còn tên template (#110); `/admin` chưa có lọc/tìm/phân trang theo API.

## 4. Backend

### 4.1 Hiện trạng

- Stack: Python 3.14, FastAPI, SQLModel, Psycopg, PostgreSQL 18, Alembic, uv. Phân lớp Router → Schema → Model → Service → Repository, DI ở `api/deps.py`; lỗi qua `AppError` + `ErrorCode` (`core/errors.py`).
- AI: `services/ai/` (Gemini Live là STT chính từ #111, Gemini STT theo lượt làm dự phòng; Gemini cho LLM/chấm điểm; VieNeu-TTS là TTS chính từ #55; `FakeAIService` mặc định cho test). Đánh giá nền #27 (BackgroundTasks + vòng quét + advisory lock).
- Không có migration mới từ #28 đến #111; schema vẫn là `0001` DB v0.2.

Bổ sung #28, #30–#38:

- **#28** API đọc transcript/kết quả và `PUT /sessions/{id}/decision`: chỉ phiên `completed` (khác: 409 `INVALID_STATUS`), không phụ thuộc trạng thái đánh giá AI. **Gọi lại thì ghi đè** (UC-17, người dùng chọn theo spec), không có mã `DECISION_ALREADY_RECORDED`, không lưu kết luận trước. Hai HR ghi cùng lúc: lần sau cùng thắng.
- **#30** `DELETE /users/{id}` dùng `get_active_user` + `cannot_modify_self` (409 `CANNOT_MODIFY_SELF`); `POST /users/{id}/restore` trả 200, 409 `EMAIL_TAKEN` khi email đã bị tài khoản khác dùng (precheck + `EmailTakenError` từ unique index). Khôi phục tài khoản đang hoạt động trả 200, không đổi gì. JWT cũ chưa hết hạn dùng lại được sau khi khôi phục.
- **#31** `api/candidate_cv.py` đọc multipart có giới hạn, kiểm PDF (`%PDF-`) và DOCX (zip có `word/document.xml`); `services/cv_storage.py` đặt tên uuid hex, kiểm đường dẫn bằng regex, mở `"xb"`. Upload: ghi file → khóa → commit → xóa file cũ. Thêm `CV_NOT_FOUND`. Volume `app-cv-data:/data/cvs`. Rủi ro (PR #92): crash giữa ghi file và commit để lại file mồ côi; tải đua với thay CV có thể 404. Mặc định `CV_STORAGE_DIR=~/.aoi/cvs` sẽ nằm ở ổ C nếu chạy backend trên host Windows.
- **#32** `QuestionRepository.save_suggestions(replace_drafts=True)` xóa mềm bản nháp AI cũ của vị trí bằng một `UPDATE` có điều kiện trong cùng transaction, **trừ bản nháp đang được phiên `draft`/`open`/`in_progress` dùng** (`_in_use_ids()`).
- **#33** `_require_ready` dùng chung cho open, PATCH, PUT questions, PUT criteria khi phiên `open` (409 `SESSION_NOT_READY` kèm lý do). `set_criteria` vẫn kiểm `WEIGHT_TOTAL_INVALID` trước; `_unusable_question_ids()` chạy cho cả `draft`/`open`, trả `QUESTION_NOT_USABLE` kèm danh sách ID. `cancel_session` qua `_get(write=True)`. Start và thao tác HR tuần tự qua khóa DB.
- **#34–#37** không đổi backend (dùng `current-turn` của #24 cho Resume; `STT_EMPTY`/`STT_UNAVAILABLE` của #25 cho ghi âm lại). Spec: không có endpoint kiểm tra micro/camera.
- **#38** không đổi API; thêm test HR thứ hai gửi `note: null` thì xóa note, cập nhật `decided_by`, `decided_at`.
- **#111** (chi tiết ở `backend/README.md`, mục "Live voice answers with Gemini Live"):
  - `AIService.open_live_transcription()` trả `LiveTranscription` (`send_audio`, `end_audio`, `texts()`, `close`); `services/ai/gemini_live.py` nói thẳng giao thức v1beta Live qua `websockets` (google-genai đang cài không có interim), `vi-VN`, `VERBATIM`, thuật ngữ IT làm custom vocabulary; key không vào log. Fake và VieNeu có bản tương ứng.
  - WebSocket `/candidate/turns/{turn_id}/answer/live` (`api/routes/candidate_live.py`): frame đầu `{"token"}`, kiểm lượt như khi trả lời rồi nhả DB, `ready` → `partial` → `eof` → `final` có chữ ký; lỗi `{"type":"error","code"}` đóng 1008 hoặc 1011 (`STT_UNAVAILABLE`). Không lưu gì, không giữ kết nối DB khi stream. Giới hạn: token 10 giây, im 30 giây, audio 310 giây, frame 64 KB.
  - `POST /candidate/turns/{turn_id}/answer/live` nhận `{text, signature}` (HMAC-SHA256 bằng `SECRET_KEY`, hạn 15 phút), lưu như `voice`. Mã lỗi mới `TRANSCRIPT_INVALID` (422), chưa có trong API spec.
  - Setting mới `GEMINI_LIVE_MODEL` (`gemini-3.5-transcribe-live`), `AI_LIVE_CONNECT_TIMEOUT_SECONDS`, `AI_LIVE_FINAL_TIMEOUT_SECONDS`. `websockets` thành dependency trực tiếp.

### 4.2 Đã kiểm tra (theo báo cáo Codex/mô tả PR, phiên Claude không chạy lại)

- #36: backend regression 97 passed (`test_interview_flow.py`, `test_candidate_access.py`, `test_candidate_answers.py`).
- #38: `test_session_results.py` 12 passed; **toàn bộ backend 608 passed**; Ruff pass. Docker riêng `aoi38`, `AI_PROVIDER=fake`, đã dọn.
- #28, #30–#33: pytest, Ruff, mypy app, `alembic check` pass theo mô tả PR; CI Test Backend pass.
- #111 (phiên Claude chạy, Docker `aoi111`, đã dọn): **toàn bộ backend 638 passed** (30 test mới), coverage 97%; `scripts/lint.sh` (mypy, ty, ruff) và typos sạch.

### 4.3 Chưa xác minh hoặc chưa làm

- Chấm điểm bằng Gemini thật và thời gian chấm (#27); nhiều worker thật song song.
- #111: độ trễ từ Stop đến text cuối và chi phí token Gemini Live chưa được log; nhiều ứng viên cùng lúc và hạn mức phiên Live chưa thử; reverse proxy production phải cho WebSocket upgrade. Transcript giữ từ đệm ("À") do `VERBATIM`; đổi chế độ cần đo lại.
- Hỏi thêm chạy đủ 2 lần ở mọi câu gốc kể cả khi trả lời "chưa biết" (thử 18/12: 2 câu gốc đều có 2 câu hỏi thêm).
- Gói miễn phí Gemini không đủ cho một buổi phỏng vấn (TTS Gemini 10 lần/ngày); trước khi dùng với ứng viên thật phải chuyển key sang gói trả phí (quyền riêng tư, hạn mức).
- Máy chủ thật chưa biết có GPU NVIDIA cho VieNeu không; không có GPU thì chỉ hiện chữ, trừ khi đặt `AI_TTS_PROVIDER=gemini`.
- Image build + `docker compose up` đầy đủ chưa chạy ở local cho các issue gần đây (CI Test Docker Compose đã pass).
- Nợ kỹ thuật, chưa tạo issue: logic hết hạn phiên `open` nằm ở nhiều chỗ (`_get`, `expire_due`, `expire_if_overdue`, vòng quét trong `main.py`); vòng quét ghi thẳng bằng `engine`; 33 lỗi mypy ở `test_interview_flow.py`.

### 4.4 Spike #85 (live transcript) — đã thay bằng Gemini Live (#111)

- Kết quả: sherpa-onnx hỏng thuật ngữ IT, vosk không dùng được ([comment](https://github.com/nhatnhm1405/aoi-platform/issues/85#issuecomment-7544341049)); Gemini Live đúng nguyên văn, text cuối 0,3 giây sau Stop ([comment 18/12](https://github.com/nhatnhm1405/aoi-platform/issues/85#issuecomment-7828381437)). Người dùng chọn Gemini Live, đã làm ở #111.
- Người dùng xác nhận 18/12: **không cần live STT tại máy nữa**. Đã xóa `D:/App/LiveSTT` (4,4 GB venv + model), gỡ worktree `issue-85`, xóa container/mạng `aoi85*`. Nhánh `feature/85-live-transcript-spike` (`42ed60d`) vẫn giữ.
- **#85 đã đóng 18/12** (completed), comment tổng kết ghi các tiêu chí bỏ theo quyết định người dùng: bộ 20 câu, WER, 5 người cùng lúc, chạy engine tại máy thành service.

### 4.5 Tài liệu phạm vi

- Spec ở repo tài liệu local `aoi docs/docs/aoi-spec-v2/` (API spec v0.1, DB v0.2, MoSCoW, kiến trúc v2, business rules). Repo tài liệu chưa có remote.
- Spec chưa theo #111: kiến trúc v2 ghi "REST, không WebSocket" và Gemini STT theo lượt; API spec 4.6 chưa có WebSocket `answer/live`, `POST answer/live`, mã `TRANSCRIPT_INVALID`. Người dùng tự sửa ở repo tài liệu.
- Sơ đồ còn ghi Gemini cho TTS, chưa sửa (`AOI-system-architecture-mvp-v2.drawio`, `docs/AOI-system-architecture-mvp.drawio`); `AOI-use-cases.drawio` chưa cập nhật theo MoSCoW.

## 5. Môi trường máy hiện tại (kiểm tra 18/12, bổ sung 23/12)

- Docker: đã xóa `aoi111-*`, `aoi85-*` (container, volume DB, mạng). Còn mạng `aoi26`, `aoi26-tts`, `vistreamasr-demo_default`; container `vistreamasr-demo-demo-1`, `friendly_mestorf` cũ không thuộc các đợt này. Volume cache `aoi10-uvcache` giữ lại (dùng chung).
- Worktree (`git worktree list`):
  - Checkout chính `aoi-platform` ở `feature/17-ai-question-suggestions` (`6db013c`).
  - `../aoi-worktrees/`: `issue-34` → `issue-38`, `issue-111` (PR #113 đã merge; có `.env` và `frontend/.env` thử lấy từ example, bị ignore), `handoff-after-17-18`, `handoff-after-38` (đều đã merge, không còn dùng), `issue-102`, `issue-103` (đã merge, gỡ được khi người dùng duyệt), `issue-104` (đang dùng). `issue-85` đã gỡ 18/12.
  - `.claude/worktrees/`: `handoff-issue-101-2ef933` (bản này, nhánh `claude/handoff-issue-101-2ef933`), `gemini-live-websocket-04a32f` (nhánh `chore/handoff-after-111`, đã merge; có `.claude/launch.json` bị ignore), `issue-63-stt-live-transcript-905809`, `resolve-pr-84-conflicts-3462f3` (có bản nháp handoff cũ chưa commit, nội dung đã gộp từ trước).
  - Ổ C `C:/Users/nghmi/.codex/worktrees/`: `3399`, `7211`, `9e2e`, `a299`, `a409` (detached HEAD, không còn dùng) và `bbb2` (`codex/25-voice-text`, có bản nháp handoff cũ chưa commit). Người dùng tự quyết có gỡ không; agent không tự gỡ.
- **15/12 Codex đã tự gỡ khoảng 28 worktree cũ khi chưa được duyệt** (issue-18 → issue-33, các worktree Codex `3d3c`, `e482`, `512d`, `fb93`..., cả `.claude/worktrees/tien-do-du-an-42126b`). Không mất nhánh hay code; chỉ mất file ignored (`node_modules`, `test-results`). Đã nhắc Codex: không gỡ worktree/nhánh/môi trường ngoài phạm vi task khi chưa được duyệt.
- App Codex hay mở task trong `C:/Users/nghmi/.codex/worktrees/` trên base cũ; mỗi lần duyệt plan phải chỉ định worktree `D:/.../aoi-worktrees/issue-<n>` từ `origin/develop` mới nhất.
- Ghi chú cách chạy trên máy này: không có `uv` trên host, `bash` trong PowerShell gọi WSL không có distro → chạy backend/test trong container uv Python 3.14 (`UV_PROJECT_ENVIRONMENT=/tmp/venv`, cache `aoi10-uvcache`; volume `aoi10-venv` bị hỏng). Trong Git Bash, lệnh `docker` cần `MSYS_NO_PATHCONV=1`; pytest import `app.main` cần `FASTAPI_ENV=development` khi chưa build frontend. Cache bun ở `D:/App/bun-cache` (`BUN_INSTALL_CACHE_DIR`). Không tải gì vào ổ C. `AI_PROVIDER=fake` cho test.
- Playwright 1.64 cần Chromium 1248, máy chỉ có 1228: khi chạy local tạo junction tạm trong `D:/App` (`chromium-1248` → `chromium-1228`, cùng headless_shell, ffmpeg, winldd) và đặt `PLAYWRIGHT_BROWSERS_PATH`; gỡ junction khi xong (đã gỡ 18/12).
- Thử local với Gemini thật: truyền `GEMINI_API_KEY` vào container qua biến môi trường (đọc từ `.env` của checkout chính), không in, không ghi file; dọn container ngay sau khi thử.
- Thư mục tool ngoài repo: `D:/App/VieNeu` (TTS, cần GPU NVIDIA), `D:/App/ViStreamASR-demo` (demo STT cũ, chưa hỏi người dùng có xóa không). `D:/App/LiveSTT` đã xóa 18/12. `D:/App/piper` (thử Piper 23/12) đã xóa. `D:/App/vbee-test/out` còn 15 file WAV thử Vbee (23/12).
- `.env` của checkout chính: người dùng thêm lại `VBEE_APP_ID`, `VBEE_TOKEN` ngày 23/12 để thử Vbee Batch; agent không in giá trị. Không dùng tiếp thì nên xóa app trên Vbee Studio và xóa hai dòng này.

## 6. Bước tiếp theo (đề xuất, chờ người dùng chọn)

1. **#108** (mục 13): merge PR #134. Phần còn lại chờ máy production.
2. Người dùng sửa spec ở repo tài liệu theo #111 (mục 4.5).
3. **#105 production** (tốn tiền, cần người dùng duyệt riêng): tạo máy `t3.small`, biến `/aoi/production/*`, bản ghi A `aoiplatform.io.vn`, snapshot hằng ngày giữ 7 bản, alarm recover, cảnh báo của #108. Trước #109: xem Dependabot #127, #128. Sau đó #109, #110; #116 làm trước buổi demo.
4. Việc nhỏ còn lại của #101: sửa kiến trúc v2 mục 9, sửa comment kết quả, tick tiêu chí (tiêu chí #102, #103 cũng chưa tick).
5. Tùy chọn cho #111: log độ trễ Stop → text cuối và token; thử nhiều ứng viên cùng lúc; cân nhắc bỏ từ đệm.
6. Issue nợ kỹ thuật nhỏ nếu người dùng muốn: `.at()`/ES2022, 33 lỗi mypy test, gộp logic hết hạn phiên.
7. Không tự bắt đầu tính năng, tạo nhánh, merge, promote hay xóa nhánh/worktree khi chưa được duyệt.

## 7. M5 Release: #101 Thiết kế triển khai AWS (đã đóng 23/12)

- Người dùng chốt 18/12 (đã ghi vào `project-context.md`, commit `49a664e`, và [comment trên #101](https://github.com/nhatnhm1405/aoi-platform/issues/101#issuecomment-7829830751)): ~~TTS trên AWS là Gemini TTS có trả phí~~ (thay ngày 23/12, xem dòng dưới), không có máy GPU; PostgreSQL trong container, CV trên volume, cả hai trên EBS (không RDS, không S3); DNS ở Cloudflare, tên miền đã có; hai EC2 riêng, staging tắt khi không dùng; ngân sách 50 đến 100 USD/tháng, chưa tính Gemini.
- **TTS chốt lại 23/12** (`project-context.md`, [comment #101](https://github.com/nhatnhm1405/aoi-platform/issues/101#issuecomment-7977913183)): mặc định **Gemini TTS gói free** (khoảng 10 lần/ngày, khoảng 1 buổi có giọng đọc, hết lượt thì hiện chữ); **khi demo dùng VieNeu trên laptop GPU của người dùng qua Cloudflare Tunnel**, việc này ở [#116](https://github.com/nhatnhm1405/aoi-platform/issues/116) (P1). Các hướng đã thử ngày 23/12 và loại:
  - Google Cloud TTS ([#115](https://github.com/nhatnhm1405/aoi-platform/issues/115), P0, đóng not planned): bật billing bị đòi nạp trước 800.000 đ.
  - Piper `vi_VN-vais1000-medium` (Docker 2 CPU): 0,3 đến 1,3 giây mỗi câu, 5 người cùng lúc khoảng 3 giây, nhưng người dùng nghe thấy giọng dở. `vi_VN-25hours_single-low` mất dấu thanh. Đã xóa `D:/App/piper`.
  - Giọng có sẵn của trình duyệt (Edge, Chrome): người dùng thử, giọng dở.
  - Vbee Batch (gói VIP không có Realtime): giọng tốt, nhưng chậm 2,4 đến 8,8 giây mỗi câu (Ngọc Huyền 24 kHz), Trung Kiên khoảng 8 đến 9 giây; hay vượt giới hạn chờ TTS 8 giây. Có thể dùng sau để tạo sẵn audio. Đã dùng khoảng 1.400 ký tự của gói. File nghe thử ở `D:/App/vbee-test/out`.
  - VieNeu CPU: khoảng 1 người (#53). Máy GPU `g4dn.xlarge` ở Singapore khoảng 0,74 USD/giờ, 24/7 khoảng 540 USD/tháng.
- Bản nháp ở repo tài liệu, thư mục riêng `aoi docs/docs/aoi-aws-deploy/` (người dùng chuyển từ `aoi-spec-v2/` ngày 18/12; chưa commit, repo đó chỉ để local):
  - `AOI-deployment-aws.md`: thiết kế đủ tiêu chí #101, mọi mục đã là [Chốt] (các mục đề xuất ghi "[Chốt] 23/12").
  - `AOI-deployment-aws-drawio-brief.md`: hướng dẫn vẽ. Người dùng muốn sơ đồ gọn: mũi tên chỉ ghi số, kèm một bảng chú thích.
  - `AOI-deployment-aws.drawio` và ảnh `aoi-aws-architecture.jpg`: agent khác của người dùng vẽ theo brief (18/12), đúng brief. Agent này đã dời hai ổ EBS ra khỏi viền khung EC2 trong `.drawio`; người dùng mở lưu lại bằng draw.io (11:43), ổ EBS staging được tạo lại với id mới. Ảnh jpg (11:30) chưa xuất lại. Sơ đồ không cần đổi theo quyết định TTS mới (mũi tên 5 tới Gemini vẫn đúng; tunnel chỉ dùng khi demo, không vẽ).
- **Người dùng duyệt toàn bộ các mục đề xuất ngày 23/12** (agent đã đổi thành "[Chốt] 23/12" trong `AOI-deployment-aws.md`): region `ap-southeast-1`; một VPC, một subnet public, không NAT; SG chỉ mở 80/443; production `t3.medium` (đổi thành `t3.small` cùng ngày, mục 11), staging `t3.small`, ổ EBS dữ liệu riêng; Cloudflare để DNS only; không SSH, dùng SSM Session Manager; secret ở Parameter Store; deploy qua GitHub OIDC, ECR, SSM Run Command (#106); log CloudWatch; snapshot hằng ngày + `pg_dump` lên S3 (bỏ phần S3 ngày 29/12, mục 13); AWS Budgets.
- Chi phí ước tính khoảng 65 đến 70 USD/tháng. Giá EC2 lấy từ trang bên thứ ba, giá EBS/snapshot/IPv4 là số tham khảo; đã kiểm lại ở #105 bằng bảng giá AWS: khoảng 43 USD/tháng với `t3.small` (mục 11).
- **Tên miền** (23/12): người dùng mua `aoiplatform.io.vn` ở iNET (1 năm, 30.000 đ năm đầu). `io.vn` có trong Public Suffix List nên Cloudflare Free nhận làm zone riêng. Production `DOMAIN=aoiplatform.io.vn`, staging `staging.aoiplatform.io.vn`, tunnel `tts.aoiplatform.io.vn` (#116). Người dùng xong bản khai/eKYC ở iNET, thêm tên miền vào Cloudflare (gói Free, zone trống) và đổi nameserver trên iNET (23/12). Agent kiểm lúc 12:21 ngày 23/12: VNNIC, 1.1.1.1 và 8.8.8.8 đều trả `ishaan.ns.cloudflare.com`, `naomi.ns.cloudflare.com`. Chưa có bản ghi nào; bản ghi A tạo ở #105.
- **Không dùng SMTP** ở v1.0.0 (người dùng chốt 23/12): biến `SMTP_*` để trống, HR tự gửi link.
- Còn mở: production chạy 24/7 cả giữa các đợt demo không.
- Rủi ro chuyển sang #102: timeout của Traefik với WebSocket `answer/live` dài 310 giây; access log của Traefik ghi token trong `/join/<token>`; bỏ `adminer` ở production.
- Tiêu chí IAM (người dùng duyệt 18/12, chưa issue M5 nào có): thêm vào [#105](https://github.com/nhatnhm1405/aoi-platform/issues/105#issuecomment-7830243443) IAM user admin có MFA trong group `aoi-admins` (root có MFA, không access key, bật IAM xem Billing) và role EC2 `aoi-prod-ec2-role`, `aoi-staging-ec2-role`; thêm vào [#106](https://github.com/nhatnhm1405/aoi-platform/issues/106#issuecomment-7830243844) OIDC provider GitHub và role `aoi-github-deploy-staging`, `aoi-github-deploy-production` giới hạn theo nhánh. Agent đã hướng dẫn người dùng tự tạo IAM user admin trên Console; chưa xác nhận đã tạo.
- Bản nháp comment kết quả cho #101 (đưa người dùng ngày 23/12, người dùng tự đăng kèm ảnh) còn ghi "Gemini TTS paid key"; phải soạn lại theo quyết định TTS mới.
- Người dùng đăng comment kết quả kèm ảnh và **đóng #101 lúc 08:57 ngày 23/12** (completed). Còn lệch: comment kết quả vẫn ghi "Gemini TTS paid key" và "Owner review: pending"; 6 ô tiêu chí chưa tick; chưa sửa kiến trúc v2 mục 9.

## 8. M5 Release: #102 Cấu hình production cho AWS (đã merge 23/12, PR #120)

- Worktree `../aoi-worktrees/issue-102`, nhánh `feature/102-production-config` từ `develop` `7663bb5`. Người dùng duyệt các đề xuất 23/12.
- Thay đổi:
  - Adminer chuyển sang `compose.override.yml` (chỉ local); production (`compose.yml` + `compose.deploy.yml`) chỉ có proxy, backend, db.
  - `compose.deploy.yml`: volume PostgreSQL, CV, chứng chỉ bind vào `${AOI_DATA_DIR:-/data/aoi}` trên ổ EBS dữ liệu; log cả ba container qua `awslogs` (`AWS_LOG_GROUP`, `AWS_REGION`); backend `${BACKEND_WORKERS:-2}` worker; mặc định `AI_PROVIDER=gemini`, `AI_TTS_PROVIDER=gemini`; access log Traefik dạng JSON, bỏ `RequestPath`.
  - `backend/app/core/log_filters.py`: che token trong `/join/<token>` ở access log của uvicorn (9 test ở `tests/core/test_log_filters.py`).
  - `.env.example`: thêm phần production dạng comment, chỉ giá trị mẫu.
  - Xóa `deploy.yml`, `deploy-docker-compose.yml`, `.fastapicloudignore`, `deployment-docker-compose.md`; viết lại `deployment.md` cho AWS; sửa chỗ nhắc FastAPI Cloud trong `development.md`, `frontend/README.md`.
- Đã kiểm (23/12, trong container): 647 test backend pass, ruff, mypy sạch; `compose config` production và local hợp lệ; build image production 3 phút 30; chạy thử stack production ở local (tắt awslogs, đổi cổng): HTTP 301 sang HTTPS, health và frontend 200, `/join/...` 200 khi `Accept: text/html`, `/api/v1/dev/ai` 404 và không có trong openapi, không có adminer, 2 worker, không còn token trong log Traefik và backend.
- Traefik v3.7 không cắt WebSocket (thử 90 giây có dữ liệu, 200 giây im lặng) nên không thêm cấu hình timeout.
- Chưa kiểm: `awslogs`, Let's Encrypt thật, lệnh đọc Parameter Store trong `deployment.md` (chờ #105); Playwright chưa chạy local.
- Lệch so với issue: không có biến `ENVIRONMENT` (repo dùng `FASTAPI_ENV`, để trống ở production); không có `BACKEND_CORS_ORIGINS` (CORS dùng `FRONTEND_HOST`, API và frontend chung tên miền); `release-notes.md` của template để cho #109.
- Máy: image `backend:latest` local đã build lại từ nhánh này; đã kéo `traefik:v3.7`; container, mạng, volume thử đã xóa.

## 9. M5 Release: #103 Logo AOI (đã merge 23/12, PR #121)

- Logo do người dùng làm bằng Claude Design, bản gốc ở `aoi docs/logo-icon/` (4 SVG: logo và icon, mỗi loại có bản nền sáng và bản `-light` cho nền tối). `favicon.png` 144x144 xuất từ `aoi-icon.svg`.
- Dùng ở trang đăng nhập, sidebar và đầu các trang ứng viên (`components/Candidate/parts.tsx`, không gắn link để ứng viên không sang trang HR). Đã xóa logo FastAPI, thư mục `img/`, `react-icons`.
- Đã kiểm: Playwright 158/158 (Docker, AI giả), Biome, build; xem ảnh sáng/tối, desktop và 390px của đăng nhập, dashboard, sidebar và `/join` với link sai. Chưa chụp riêng trang kiểm tra micro, camera và phòng phỏng vấn.
- Trang đăng nhập trên mobile không có logo (khung chứa logo vốn ẩn ở màn nhỏ). Trang ứng viên vẫn dùng nút xanh dương `#2563eb`, logo màu teal; chưa quyết có đồng bộ màu không.
- Ý tưởng để sau v1.0.0, chưa tạo issue: icon trong phòng phỏng vấn đổi giữa dấu hỏi và micro theo lượt AI hỏi/ứng viên trả lời.

## 10. M5 Release: #104 Cập nhật thư viện (đã đóng 23/12)

- Worktree `../aoi-worktrees/issue-104`, nhánh `feature/104-dependency-updates`. Một PR thay cho #77 và #80 vì image Playwright (#77) và gói npm Playwright (#80) phải nâng cùng lúc.
- Nâng: Playwright 1.65.1 (npm và image), Vite, axios 1.21.1, TanStack, Tailwind Vite, lucide-react, react-hook-form, Biome 2.6.11, react-email 6.11.16 và các gói nhỏ khác trong #80. `bun install` chỉ lấy bản đã ra ít nhất 7 ngày.
- **Để sau v1.0.0** (người dùng duyệt 23/12): TypeScript 7 (làm hỏng bộ sinh API client `openapi-ts`, là lý do Playwright của #80 đỏ) và `@hookform/resolvers` 7 (chưa thử).
- Kéo theo: Biome mới đổi cách xuống dòng ở 3 file, không đổi logic; hook `local-biome-check` thêm `pass_filenames: false` vì Biome mới báo lỗi khi nhận đường dẫn tính từ gốc repo.
- Đã kiểm: Playwright 158/158 với `--fail-on-flaky-tests` (Docker, AI giả); Biome, build; mẫu email xuất ra giống hệt bản cũ; tổng JS sau nén gần như không đổi (299 KB).
- Sửa test chạy lúc được lúc không "Orb follows audio..." (`interview-answers.spec.ts`): test trả lời request giả trước khi request tới. Với bản mới đỏ 9/17 lần, sau khi sửa qua 30/30. Lỗi ở test, không phải app.
- PR: [#123](https://github.com/nhatnhm1405/aoi-platform/pull/123). Dependabot tự đóng #80 ngày 23/12 và mở #122 (37 gói) thay thế; #122 vẫn có TypeScript 7 nên CI đỏ. So với #123, #122 còn thêm các bản nhỏ (Playwright 1.66.0, axios 1.22.0, Radix, react-router 1.171, react-email 6.11.20...), chưa nâng.
- #79 (`setup-uv` 10.4.2, `zizmor-action` 0.9.2): đã đọc changelog, mã commit khớp bản chính thức, CI 13/13 trên `develop` có #102. Đã nhờ Dependabot rebase để có #103, bot chưa làm (23/12). Người dùng đã duyệt merge khi CI xanh.
- #78 (Traefik 3.8): Dependabot tự đóng 23/12 ("no longer updatable"). Giữ `traefik:v3.7`, bản đã thử ở #102.
- #123 và #79 đã merge 23/12 (`develop` `b093fee`), #77 và #122 đã đóng. `.github/dependabot.yml` bỏ qua bản nâng lớn của `typescript` và `@hookform/resolvers`; gỡ hai quy tắc này khi nâng sau v1.0.0.
- Dependabot báo thiếu nhãn `github_actions`, `internal` trên repo; chưa tạo.

## 11. M5 Release: #105 Hạ tầng AWS (staging xong 23/12, production chưa tạo)

- Worktree `../aoi-worktrees/issue-105`, nhánh `feature/105-provision-aws` (tạo từ `b093fee`). Script ở `scripts/aws/`, các bước ghi trong `deployment.md`.
- **Tài khoản AWS riêng cho AOI** (người dùng chọn 23/12): số cuối `8076`, IAM user `aoi-nhat-admin` trong group `aoi-admins`. Root có MFA, không access key; IAM xem Billing được. Phiên CLI nằm ở profile `default`, dễ bị thay khi đăng nhập dự án khác, nên script bắt buộc `AOI_AWS_ACCOUNT`. Không đụng budget `Trang Monthly Cost Budget` và role `trangFunction-role-*` có sẵn.
- **Gói Free, hết hạn 14/03/2027**, còn khoảng 199 USD credit (23/12). **Người dùng chốt 23/12: production dùng `t3.small` thay `t3.medium` và ở lại gói Free** (`t3.medium` không có trong gói Free). Cả hai môi trường khoảng 43 USD/tháng, credit đủ tới hết hạn. Tài khoản bị đóng khi hết hạn hoặc hết credit, nên phải backup lần cuối (hoặc nâng gói Paid) trước ngày đó. RAM đo ở #107: khoảng 1,1/1,9 GB với một ứng viên; chưa thử nhiều người cùng lúc.
- Đã tạo: budget `aoi-monthly`, `aoi-vpc`, hai Security Group, ECR `aoi-backend`, log group `/aoi/staging`, role `aoi-staging-ec2-role`, 11 biến `/aoi/staging/*`, máy `aoi-staging` (`i-0f3a65b28bd3e32c5`, IP `54.254.219.129`), bản ghi A `staging` ở Cloudflare, lịch `aoi-staging-stop-22h`.
- Đã kiểm trên máy thật: chạy lệnh qua SSM Run Command được (chưa mở phiên Session Manager bằng tay), cổng 22 và 5432 bị chặn từ ngoài, đọc đủ biến staging, bị chặn với production, đăng nhập ECR, ghi log `awslogs`, HTTPS với chứng chỉ Let's Encrypt thật (trang thử, đã gỡ; chứng chỉ giữ ở `/data/aoi/certificates`), lịch tắt máy, bật lại máy thì ổ dữ liệu tự gắn.
- Script trong repo là bản sắp xếp lại từ các lệnh đã chạy. Đã so chính sách role, role tắt máy và lịch: giống hệt trên AWS; lệnh tạo máy qua `--dry-run`. Chưa chạy lại từ đầu trên tài khoản trống.
- Gemini key, app chạy thật và việc ghi `.env` từ Parameter Store đã kiểm qua #106 và #107.
- Còn lại của #105: production (người dùng duyệt riêng), snapshot hằng ngày, alarm recover. Snapshot staging đã có (mục 13).
- Máy staging tự tắt lúc 22:00; bật bằng tay khi cần, app tự chạy lại. Repo đang **public** (phát hiện 23/12), nên log workflow ai cũng xem được.

## 12. M5 Release: #106 Workflow deploy (đã đóng)

- Worktree `../aoi-worktrees/issue-106`. PR #130 đã merge 23/12; `develop` lên `staging` lần đầu qua PR #131 (`bed555c`).
- `.github/workflows/deploy.yml` (chạy tay): kiểm nhánh, build và đẩy image lên ECR theo mã commit, gửi `scripts/deploy/server.sh` qua SSM Run Command, gọi health check. Rollback bằng ô `rollback_commit`: dùng lại image cũ, không chạy migration.
- `scripts/aws/6-github-deploy.sh` tạo OIDC provider và hai role `aoi-github-deploy-*`. **Lệch thiết kế #101:** repo dùng định dạng `sub` mới của GitHub có ID (`repo:nhatnhm1405@187357833/aoi-platform@1451060806:ref:refs/heads/...`); mẫu cũ trong thiết kế không khớp.
- Workflow không dùng GitHub Environments, vì khi đó `sub` không còn tên nhánh. Không tự bật máy staging: role chỉ có quyền đẩy image và gửi lệnh, thêm quyền đọc trạng thái máy và kết quả lệnh.
- Đã kiểm: actionlint, shellcheck, zizmor; `server.sh` với `docker` và `aws` giả (deploy, rollback, migration lỗi); chặn sai nhánh, sai commit.
- Đã chạy thật: script số 6, secret `AWS_ACCOUNT_ID`; deploy lần đầu lên staging 23/12 xanh (khoảng 3 phút), HTTPS, trang đăng nhập, trang ứng viên, migration, sao lưu và log đều ổn; RAM lúc rảnh khoảng 1,0/1,9 GB. Bật lại máy ngày 29/12 thì app tự chạy.
- **Lỗi rollback tìm thấy 29/12:** workflow báo ECR không còn image dù image vẫn có, vì `docker manifest inspect` nhiều khả năng thiếu quyền. Đã đổi sang `aws ecr batch-get-image` (PR #132). Chạy thật 29/12 đều xanh: deploy `913696a` (114 giây), rollback về `bed555c` (60 giây, không đụng database), deploy lại `913696a` (78 giây).
- Lịch tắt 22:00 chạy đúng mỗi tối từ 23/12. Credit còn 198,62 USD (29/12).
- PR Dependabot #127 (Playwright image) và #128 (22 gói npm) còn mở, chưa xem; phải nâng Playwright ở hai nơi cùng lúc.

## 13. M5 Release: #108 Sao lưu và runbook (đang làm 29/12)

- Worktree `../aoi-worktrees/issue-108`, nhánh `feature/108-runbook`, PR #134: thêm `runbook.md`, sửa `deployment.md`.
- **Người dùng chốt 29/12: bỏ `pg_dump` hằng đêm lên S3.** Snapshot đã gồm cả database lẫn CV. Đổi lại, production có thể mất tối đa khoảng một ngày dữ liệu. `project-context.md` (đoạn Triển khai AWS) còn ghi `pg_dump` lên S3, chưa sửa.
- Người dùng tự làm trên Console: tag `aoi:backup=staging` cho ổ dữ liệu 10 GiB; lịch Data Lifecycle Manager mỗi Chủ nhật 23:00 giờ Việt Nam, giữ 2 bản, đang bật (chưa tới lần chạy đầu).
- **Thử khôi phục đạt 29/12** từ bản chụp tay `restore test`: số tài khoản, ứng viên, phiên và file CV giống bản đang chạy ([kết quả](https://github.com/nhatnhm1405/aoi-platform/issues/108#issuecomment-8173583356)). Ổ tạm đã xóa; bản chụp tay còn giữ, xóa được sau khi có bản tự động.
- Chưa thử: khôi phục đè lên dữ liệu thật (bước 6 trong runbook), đổi `POSTGRES_PASSWORD`.
- Còn lại, chờ production (#105): snapshot hằng ngày, cảnh báo (health check hoặc dung lượng ổ). Không đặt cảnh báo health check cho staging vì máy tắt mỗi tối.

## 14. M5 Release: #107 Smoke test staging (đã đóng 29/12)

- Người dùng thử với Gemini thật, gói free: giọng nói (máy tính và điện thoại), trả lời bằng chữ, camera trên máy tính, gợi ý câu hỏi, upload CV, chấm điểm, kết luận, tải lại trang, khóa và khôi phục tài khoản đều đạt. Kết quả nằm trong comment của #107.
- Tốc độ: câu tiếp theo khoảng 3 giây, chấm điểm khoảng 1 giây. Một lần mở phiên mất 11 giây do Gemini hết giờ chờ hai lần; gặp lại thì tạo issue.
- Upload CV bị từ chối (400) hai lần trước khi được, chưa rõ lý do; app chỉ nhận PDF và DOCX.
- Chưa thử: nhiều ứng viên cùng lúc, camera trên điện thoại, nút Retry evaluation, đăng nhập khi tài khoản đang khóa. Chưa xác nhận: ghi âm lại, có nghe được giọng đọc câu hỏi.
