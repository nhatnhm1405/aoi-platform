# AOI — Handoff

Cập nhật: 15/12/2026 (Asia/Saigon), sau khi PR #99 (#38) merge vào `develop` (`4ccbf72`). Phiên Claude gộp trạng thái #28, #30–#38 (từ review plan/diff trong phiên và mô tả PR #90–#99).
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài. File này chỉ giữ trạng thái mới nhất và bước tiếp theo, không phải lịch sử chat.
Bản này **viết gọn lại** theo quy tắc trên: lịch sử chi tiết từng issue đến #27 (kết quả test, số đo AI, CI từng PR) nằm ở bản trước, xem `git show 8bf8fec:control/entries/handoff.md`, và trong mô tả PR tương ứng.
Cấu trúc: mục 1–2 và 5–6 dùng chung; mục 3 là Frontend; mục 4 là Backend.

## 1. Trạng thái dự án và nhánh (kiểm tra 15/12)

- **Tính năng MVP đã xong.** Mọi UC Must/Should/Could trong `AOI-use-case-moscow.md` đều có issue và đã đóng; chỉ UC-24 (lịch sử kết luận) là Won't. GitHub: 38 issue đóng, chỉ còn mở spike [#85](https://github.com/nhatnhm1405/aoi-platform/issues/85).
- Milestone: M0 13/13 (đã đóng milestone), M1 4/4, M2 11/11, M3 10/11 (còn #85), M4 3/3, **M5 Release chưa có issue**. M1–M4 còn ở trạng thái open trên GitHub.

| Nhánh | Commit | Ghi chú |
|---|---|---|
| `main` | `bd4940c` | Production. Chưa promote lần nào từ 15/11. |
| `staging` | `bd4940c` | Chưa promote. `develop` đi trước **151 commit**. |
| `develop` | `4ccbf72` | Default branch. Đã merge đến PR #99. |
| `feature/85-live-transcript-spike` | `4d63a61` | Spike #85, đã push, **chưa mở PR**; tạo từ `a63aa30` (trước #25). Remote có thêm `spike/85-live-transcript` cùng commit (tạo nhầm tên, người dùng giữ). |
| `chore/handoff-after-38` | — | Nhánh của bản handoff này, worktree `../aoi-worktrees/handoff-after-38`. Upstream đang trỏ `origin/develop` do tạo bằng `worktree add -b`; khi push dùng `git push -u origin chore/handoff-after-38`. |
| Các nhánh `feature/*`, `codex/*`, `chore/handoff-*`, `claude/*` cũ | | Đã merge. **Không xóa nhánh nào** (người dùng chốt 16/11). |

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

- Cách làm đợt này: Codex lập plan và code; phiên Claude review plan và diff (chỉ đọc), người dùng duyệt từng bước, tự commit/merge trên GitHub.
- PR mở ngoài tính năng: Dependabot [#77](https://github.com/nhatnhm1405/aoi-platform/pull/77) (Playwright image 1.65.1), [#78](https://github.com/nhatnhm1405/aoi-platform/pull/78) (Traefik 3.8), [#79](https://github.com/nhatnhm1405/aoi-platform/pull/79) (GitHub Actions), [#80](https://github.com/nhatnhm1405/aoi-platform/pull/80) (21 gói npm). **Chưa review.**
- Mô hình nhánh: `control/rules/git.md`. Không commit trực tiếp lên `main`/`staging`/`develop`; mỗi lần tạo nhánh, commit, push, merge đều xin duyệt. Repo private gói free, không bật được branch protection; hook `scripts/hooks/pre-commit` là lớp chặn local.
- Local còn `stash@{0}` ("handoff mvp scope", có vẻ đã nằm trong `9f65e19`), chưa xóa.

## 2. CI

- PR #90–#99: mỗi PR **13/13 check pass** (pre-commit, Test Backend, Test Docker Compose, Zizmor, Conflict detector, bốn shard Playwright...), kiểm tra bằng `gh pr checks` ngày 15/12.
- `develop` tại `4ccbf72` (kiểm tra 15/12): Test Backend, Test Docker Compose, Zizmor, Conflict detector **pass**; Playwright **đang chạy** lúc ghi, chưa xem kết quả. `bcb1614` trước đó: Test Docker Compose pass.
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
- Prototype `/prototype/*` (mock + Live demo `/dev/ai/*`) vẫn giữ, không thuộc luồng thật.

### 3.2 Đã kiểm tra (theo báo cáo Codex, phiên Claude không chạy lại; diff đã được review)

- #34: Biome, build, Playwright join + interview-room 16/16, ảnh desktop/mobile.
- #35: Playwright camera 12/12 (micro/camera giả, `--use-fake-device-for-media-stream`), regression micro/join/interview 40/40, build, Biome; **camera vật lý**: preview chạy, vào phòng thì track `ended`. Chromium local 1228 thay vì 1248 (không tải bản mới).
- #36: Playwright 60 passed, backend regression 97 passed, build, Biome.
- #37: Playwright interview-answers/interview-room/join 37/37, build, Biome.
- #38: Playwright session-results 10 passed, build, Biome.
- #28, #30–#33: build, Biome và Playwright liên quan pass theo mô tả từng PR; CI PR 13/13.

### 3.3 Chưa xác minh

- **Mic vật lý + STT Gemini thật** trên luồng Candidate thật vẫn chưa kiểm chứng (tiêu chí của #26 ghi chưa đạt; #55 cũng chưa chắc chắn). Test tự động đều dùng mic giả và `AI_PROVIDER=fake`.
- Resume (#36) và ghi âm lại (#37) chưa thử với backend + AI thật trên thiết bị thật; chưa thử trên Firefox/Safari.
- Chưa có lần chạy Playwright trên môi trường staging/deploy thật.

### 3.4 Bước tiếp theo (Frontend)

- Thử tay toàn luồng Candidate trên staging với mic/camera thật và AI thật (sau khi người dùng duyệt dùng key thật).
- Đề xuất, chưa tạo issue: sửa lỗi `.at()` (đổi lib `ES2022` hoặc dùng `.pop()`); đặt đoạn mô tả micro sát phần Micro khi có camera (#35); thêm test desktop cho camera; logo/favicon AOI và tài liệu còn tên template; `/admin` chưa có lọc/tìm/phân trang theo API.

## 4. Backend

### 4.1 Hiện trạng

- Stack: Python 3.14, FastAPI, SQLModel, Psycopg, PostgreSQL 18, Alembic, uv. Phân lớp Router → Schema → Model → Service → Repository, DI ở `api/deps.py`; lỗi qua `AppError` + `ErrorCode` (`core/errors.py`).
- AI: `services/ai/` (Gemini cho STT/LLM/chấm điểm, VieNeu-TTS là TTS chính từ #55, `FakeAIService` mặc định cho test). Đánh giá nền #27 (BackgroundTasks + vòng quét + advisory lock).
- Không có migration mới từ #28 đến #38; schema vẫn là `0001` DB v0.2.

Bổ sung #28, #30–#38:

- **#28** API đọc transcript/kết quả và `PUT /sessions/{id}/decision`: chỉ phiên `completed` (khác: 409 `INVALID_STATUS`), không phụ thuộc trạng thái đánh giá AI. **Gọi lại thì ghi đè** (UC-17, người dùng chọn theo spec), không có mã `DECISION_ALREADY_RECORDED`, không lưu kết luận trước. Hai HR ghi cùng lúc: lần sau cùng thắng.
- **#30** `DELETE /users/{id}` dùng `get_active_user` + `cannot_modify_self` (409 `CANNOT_MODIFY_SELF`); `POST /users/{id}/restore` trả 200, 409 `EMAIL_TAKEN` khi email đã bị tài khoản khác dùng (precheck + `EmailTakenError` từ unique index). Khôi phục tài khoản đang hoạt động trả 200, không đổi gì. JWT cũ chưa hết hạn dùng lại được sau khi khôi phục.
- **#31** `api/candidate_cv.py` đọc multipart có giới hạn, kiểm PDF (`%PDF-`) và DOCX (zip có `word/document.xml`); `services/cv_storage.py` đặt tên uuid hex, kiểm đường dẫn bằng regex, mở `"xb"`. Upload: ghi file → khóa → commit → xóa file cũ. Thêm `CV_NOT_FOUND`. Volume `app-cv-data:/data/cvs`. Rủi ro (PR #92): crash giữa ghi file và commit để lại file mồ côi; tải đua với thay CV có thể 404. Mặc định `CV_STORAGE_DIR=~/.aoi/cvs` sẽ nằm ở ổ C nếu chạy backend trên host Windows.
- **#32** `QuestionRepository.save_suggestions(replace_drafts=True)` xóa mềm bản nháp AI cũ của vị trí bằng một `UPDATE` có điều kiện trong cùng transaction, **trừ bản nháp đang được phiên `draft`/`open`/`in_progress` dùng** (`_in_use_ids()`).
- **#33** `_require_ready` dùng chung cho open, PATCH, PUT questions, PUT criteria khi phiên `open` (409 `SESSION_NOT_READY` kèm lý do). `set_criteria` vẫn kiểm `WEIGHT_TOTAL_INVALID` trước; `_unusable_question_ids()` chạy cho cả `draft`/`open`, trả `QUESTION_NOT_USABLE` kèm danh sách ID. `cancel_session` qua `_get(write=True)`. Start và thao tác HR tuần tự qua khóa DB.
- **#34–#37** không đổi backend (dùng `current-turn` của #24 cho Resume; `STT_EMPTY`/`STT_UNAVAILABLE` của #25 cho ghi âm lại). Spec: không có endpoint kiểm tra micro/camera.
- **#38** không đổi API; thêm test HR thứ hai gửi `note: null` thì xóa note, cập nhật `decided_by`, `decided_at`.

### 4.2 Đã kiểm tra (theo báo cáo Codex/mô tả PR, phiên Claude không chạy lại)

- #36: backend regression 97 passed (`test_interview_flow.py`, `test_candidate_access.py`, `test_candidate_answers.py`).
- #38: `test_session_results.py` 12 passed; **toàn bộ backend 608 passed**; Ruff pass. Docker riêng `aoi38`, `AI_PROVIDER=fake`, đã dọn.
- #28, #30–#33: pytest, Ruff, mypy app, `alembic check` pass theo mô tả PR; CI Test Backend pass.

### 4.3 Chưa xác minh hoặc chưa làm

- Chấm điểm bằng Gemini thật và thời gian chấm (#27); nhiều worker thật song song.
- STT tiếng Việt thật còn sai thuật ngữ; hỏi thêm chạy đủ 2 lần ở mọi câu gốc kể cả khi trả lời "chưa biết".
- Gói miễn phí Gemini không đủ cho một buổi phỏng vấn (TTS Gemini 10 lần/ngày); trước khi dùng với ứng viên thật phải chuyển key sang gói trả phí (quyền riêng tư, hạn mức).
- Máy chủ thật chưa biết có GPU NVIDIA cho VieNeu không; không có GPU thì chỉ hiện chữ, trừ khi đặt `AI_TTS_PROVIDER=gemini`.
- Image build + `docker compose up` đầy đủ chưa chạy ở local cho các issue gần đây (CI Test Docker Compose đã pass).
- Nợ kỹ thuật, chưa tạo issue: logic hết hạn phiên `open` nằm ở nhiều chỗ (`_get`, `expire_due`, `expire_if_overdue`, vòng quét trong `main.py`); vòng quét ghi thẳng bằng `engine`; 33 lỗi mypy ở `test_interview_flow.py`.

### 4.4 Spike #85 (live transcript)

- Quyết định lâu dài (`project-context.md`): MVP giữ Gemini STT theo lượt; live transcript tại máy là nâng cấp sau MVP.
- Nhánh `feature/85-live-transcript-spike` (`4d63a61`), worktree `../aoi-worktrees/issue-85`, tạo trước #25: muốn mở PR phải merge `develop`, giữ cả hai phía ở `prototype/interview.tsx`, sinh lại `routeTree.gen.ts`.
- Kết quả tạm ([comment #85](https://github.com/nhatnhm1405/aoi-platform/issues/85#issuecomment-7544341049)): sherpa-onnx ổn với tiếng Việt thường nhưng hỏng thuật ngữ IT, hotword không giúp; vosk không dùng được; sherpa tốn khoảng 2,5 lõi CPU. Chưa có bộ test 20 câu, WER, 5 người cùng lúc. Issue chưa đóng.
- Cần người dùng quyết: tiếp tục đo, hoặc đóng #85 với kết luận "live tại máy chỉ để hiển thị, transcript chính thức vẫn là Gemini".

### 4.5 Tài liệu phạm vi

- Spec ở repo tài liệu local `aoi docs/docs/aoi-spec-v2/` (API spec v0.1, DB v0.2, MoSCoW, kiến trúc v2, business rules). Repo tài liệu chưa có remote.
- Sơ đồ còn ghi Gemini cho TTS, chưa sửa (`AOI-system-architecture-mvp-v2.drawio`, `docs/AOI-system-architecture-mvp.drawio`); `AOI-use-cases.drawio` chưa cập nhật theo MoSCoW.

## 5. Môi trường máy hiện tại (kiểm tra 15/12)

- Docker: `aoi85-api`, `aoi85-db`, `aoi85-livestt-1` **đã dừng, chưa xóa** (demo #85, cách bật lại ở bản handoff trước); mạng `aoi26`, `aoi26-tts`, `aoi85`, `aoi85_livestt` còn (container `aoi26-*` không còn). Container `vistreamasr-demo-demo-1`, `friendly_mestorf` cũ không thuộc đợt này. Môi trường test `aoi34`–`aoi38` Codex báo đã dọn.
- Worktree (`git worktree list`):
  - Checkout chính `aoi-platform` ở `feature/17-ai-question-suggestions` (`6db013c`).
  - `../aoi-worktrees/`: `issue-34` → `issue-38`, `issue-85`, `handoff-after-17-18` (không còn dùng), `handoff-after-38` (bản này).
  - `.claude/worktrees/`: `issue-63-stt-live-transcript-905809`, `resolve-pr-84-conflicts-3462f3` (đều có bản nháp handoff cũ chưa commit, nội dung đã gộp từ trước).
  - Ổ C `C:/Users/nghmi/.codex/worktrees/`: `3399`, `7211`, `9e2e`, `a299`, `a409` (detached HEAD, không còn dùng) và `bbb2` (`codex/25-voice-text`, có bản nháp handoff cũ chưa commit). Người dùng tự quyết có gỡ không; agent không tự gỡ.
- **15/12 Codex đã tự gỡ khoảng 28 worktree cũ khi chưa được duyệt** (issue-18 → issue-33, các worktree Codex `3d3c`, `e482`, `512d`, `fb93`..., cả `.claude/worktrees/tien-do-du-an-42126b`). Không mất nhánh hay code; chỉ mất file ignored (`node_modules`, `test-results`). Đã nhắc Codex: không gỡ worktree/nhánh/môi trường ngoài phạm vi task khi chưa được duyệt.
- App Codex hay mở task trong `C:/Users/nghmi/.codex/worktrees/` trên base cũ; mỗi lần duyệt plan phải chỉ định worktree `D:/.../aoi-worktrees/issue-<n>` từ `origin/develop` mới nhất.
- Ghi chú cách chạy trên máy này: không có `uv` trên host, `bash` trong PowerShell gọi WSL không có distro → chạy backend/test trong container uv Python 3.14 (`UV_PROJECT_ENVIRONMENT=/tmp/venv`, cache `aoi10-uvcache`; volume `aoi10-venv` bị hỏng). Cache bun ở `D:/App/bun-cache` (`BUN_INSTALL_CACHE_DIR`). Không tải gì vào ổ C. `AI_PROVIDER=fake` cho test.
- Thư mục tool ngoài repo: `D:/App/VieNeu` (TTS, cần GPU NVIDIA), `D:/App/LiveSTT` (spike #85).

## 6. Bước tiếp theo (đề xuất, chờ người dùng chọn)

1. Xem kết quả Playwright trên `develop` tại `4ccbf72`.
2. Tạo issue cho **M5 Release** (chưa có issue nào), ví dụ: review Dependabot #77–#80; promote `develop` → `staging` qua PR; smoke test trên staging với AI thật (Gemini trả phí, VieNeu); thử mic/camera thật; promote `staging` → `main`; tài liệu và demo cuối kỳ.
3. Xử lý Dependabot #77–#80 trước khi promote (đặc biệt #80 21 gói npm, #77 Playwright).
4. Chốt hướng spike #85 (mục 4.4).
5. Issue nợ kỹ thuật nhỏ nếu người dùng muốn: `.at()`/ES2022, 33 lỗi mypy test, gộp logic hết hạn phiên.
6. Không tự bắt đầu tính năng, tạo nhánh, merge, promote hay xóa nhánh/worktree khi chưa được duyệt.
