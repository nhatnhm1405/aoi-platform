# AOI — Handoff

Cập nhật: 09/12/2026 (Asia/Saigon).
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài. File này chỉ giữ trạng thái mới nhất và bước tiếp theo, không phải lịch sử chat.
Cấu trúc: mục 1–2 và 5–6 dùng chung; mục 3 là Frontend; mục 4 là Backend.

## 1. Trạng thái nhánh (kiểm tra 09/12)

- #20 và #22 làm song song, mỗi issue một worktree (`../aoi-worktrees/issue-20`, `../aoi-worktrees/issue-22`), theo `rules/git.md`. #20 merge qua [PR #75](https://github.com/nhatnhm1405/aoi-platform/pull/75) tại `714b8b7` ngày 30/11 (commit tính năng `9381cb9`). #22 merge qua [PR #76](https://github.com/nhatnhm1405/aoi-platform/pull/76) tại `0af9ed0` ngày 09/12 (commit tính năng `243f0ba`). Cả hai issue đã đóng.
- Sau khi #20 merge, PR #76 xung đột ở `frontend/src/client/index.ts` và `sdk.gen.ts`: hai bên cùng sửa một dòng export/import dài do generator viết. Người dùng tự giải theo cách của `rules/git.md`: merge `origin/develop`, sinh lại client từ OpenAPI của code đã gộp, commit `585604e`. Kiểm tra 09/12: merge commit không còn dấu conflict; `index.ts` có cả `CandidateService` lẫn `SessionListItem`, `sdk.gen.ts` có cả `listSessions` lẫn `getCandidateSession`; sinh lại SDK từ backend tại `585604e` không tạo diff.
- Handoff sau #20, #22 gộp một lần trên `chore/handoff-after-20-22`, tạo từ `origin/develop` (`0af9ed0`), worktree `../aoi-worktrees/handoff-after-20-22`. Chưa commit, chưa push khi viết.
- #17 đã merge qua [PR #72](https://github.com/nhatnhm1405/aoi-platform/pull/72) tại `6b77ba9`; #18 qua [PR #71](https://github.com/nhatnhm1405/aoi-platform/pull/71) tại `60e4b2f`, đều vào `develop` ngày 30/11. Hai issue đã đóng. Commit tính năng #17: `6db013c`; #18: `d7961dc`, sau tích hợp `develop` và sửa lỗi HTTP: `1ecc69c`.
- #19 đã merge qua [PR #73](https://github.com/nhatnhm1405/aoi-platform/pull/73) vào `develop` tại `cbbefa1` ngày 30/11, issue đã đóng. Commit tính năng `3d6f8a9` (phiên Codex, worktree `C:/Users/nghmi/.codex/worktrees/8c87/aoi-platform`); sau review, `41ca30e` sửa lỗi frontend và thêm test (người dùng duyệt sửa, commit, push).
- Handoff sau #17, #18, #19 gộp một lần trên `chore/handoff-after-19`, tạo từ `origin/develop` (`cbbefa1`), dựa trên bản nháp chưa commit ở `../aoi-worktrees/handoff-after-17-18` (người dùng chọn gộp 30/11). Bản nháp đó và nhánh `chore/handoff-after-17-18` không còn dùng; chưa xóa. Checkout chính khi kiểm tra còn ở `feature/17-ai-question-suggestions` tại `6db013c`, chưa chuyển sang `develop`. Giữ tất cả nhánh, không xóa.

| Nhánh | Commit | Ghi chú |
|---|---|---|
| `main` | `bd4940c` | Production. 3 commit 15/11 đi thẳng vào đây, trước khi có mô hình nhánh. |
| `staging` | `bd4940c` | Tạo từ `main`, chưa promote gì. |
| `develop` | `0af9ed0` | Default branch trên GitHub. Đã merge (trên GitHub) PR #6 (#5 Sprint 0), #29, #40, #42, #43 (#7 phân lớp), #44, #45 (#8 DB v0.2), #46 (#9 đổi tên AOI), #47 (handoff sau #9), #48 (handoff trước #10), #49 (#10 AI adapter, merge 22/11), #50 (handoff sau #10), #52 (#51 demo giọng nói, merge 23/11), #54 (#53 spike VieNeu-TTS, merge 23/11), #56 (#55 VieNeu-TTS là TTS chính, merge 23/11), #57 (handoff sau #55, merge 23/11), #58 (#11 phân quyền, merge 23/11), #59 (#12 đăng nhập theo vai trò, merge 30/11), #60 (#13 Admin quản lý tài khoản, merge 30/11), #61 (promote bằng PR và README ngắn, merge 30/11). PR #62 (handoff sau #13), PR #64 (issue #14), PR #65 (handoff sau #14), PR #66 (issue #15), PR #67 (handoff sau #15) và PR #68 (issue #16) đã merge ngày 30/11. PR #69 (handoff sau #16), #70 (quy tắc làm song song), #72 (#17), #71 (#18) và #73 (#19) cũng đã merge ngày 30/11. PR #74 (handoff sau #19) và #75 (#20) merge 30/11; PR #76 (#22) merge 09/12. Trước Sprint 0 các nhánh setup merge ở local. |
| `feature/22-candidate-access` | `585604e` | Đã merge qua PR #76 (`0af9ed0`), issue #22 đã đóng. Worktree `../aoi-worktrees/issue-22` còn, sạch. Giữ nhánh. |
| `feature/20-session-monitoring` | `9381cb9` | Đã merge qua PR #75 (`714b8b7`), issue #20 đã đóng. Worktree `../aoi-worktrees/issue-20` còn. Giữ nhánh. |
| `feature/19-open-session-link` | `41ca30e` | Đã merge qua PR #73 (`cbbefa1`), issue #19 đã đóng. Bản local trong worktree Codex còn ở `3d6f8a9` (chậm 1 commit). Giữ nhánh. |
| `feature/17-ai-question-suggestions` | `6db013c` | Đã merge qua PR #72 (`6b77ba9`), issue #17 đã đóng. Giữ nhánh. |
| `feature/18-draft-sessions` | `1ecc69c` | Đã merge qua PR #71 (`60e4b2f`), issue #18 đã đóng. Giữ nhánh. |
| `feature/16-question-bank` | `74bbf7b` | Đã merge vào `develop` qua PR #68 (`0372d7d`), issue #16 đã đóng. Giữ nhánh, không xóa. |
| `feature/15-candidates-crud` | `ec10f60` | Đã merge vào `develop` qua PR #66 (`dc80081`), issue #15 đã đóng. Giữ nhánh, không xóa. |
| `feature/14-job-positions` | `427642b` | Đã merge vào `develop` qua PR #64 (`1874ca9`), issue #14 đã đóng. Nhánh được giữ lại; không xóa nhánh. |
| `feature/branching-setup`, `feature/ignore-launch-json`, `feature/update-handoff`, `feature/handoff-fe-be-sections`, `feature/5-sprint0-setup`, `feature/handoff-mvp-scope`, `feature/7-backend-layering`, `feature/8-db-v02-models`, `feature/9-rename-aoi`, `chore/handoff-after-9`, `chore/handoff-before-10`, `feature/10-ai-adapter`, `chore/handoff-after-10`, `feature/51-ai-voice-demo`, `feature/53-vieneu-tts`, `feature/55-vieneu-main-tts`, `chore/handoff-after-55`, `feature/11-role-permissions`, `feature/12-role-login`, `feature/13-admin-manage-users`, `chore/promote-via-pr` | | Đã merge. **Không xóa nhánh nào** (người dùng chốt 16/11). Các nhánh handoff dùng tiền tố `chore/`, khác mô hình `feature/*` trong `rules/git.md`; chưa chốt có ghi vào quy tắc không. |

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

- [PR #76](https://github.com/nhatnhm1405/aoi-platform/pull/76) (#22): trên `243f0ba` 13/13 check pass; sau merge `develop` (`585604e`) **13/13 check pass**, gồm pre-commit, Test Backend, Test Docker Compose, Zizmor và bốn shard Playwright. Trên `develop` tại `0af9ed0` (kiểm tra 09/12): Zizmor, Test Backend pass; Test Docker Compose, Conflict detector, Playwright còn đang chạy.
- [PR #75](https://github.com/nhatnhm1405/aoi-platform/pull/75) (#20): **13/13 check pass**. Trên `develop` tại `714b8b7`: Test Docker Compose, Conflict detector pass (các workflow khác chưa xem lại).
- [PR #73](https://github.com/nhatnhm1405/aoi-platform/pull/73) (#19): trên `3d6f8a9` 13/13 check pass; trên commit cuối `41ca30e` **14/14 check pass**, gồm pre-commit, Test Backend, Test Docker Compose, Zizmor và bốn shard Playwright (có test UI mới). Sau merge lên `cbbefa1`: cả năm workflow (Conflict detector, Zizmor, Test Backend, Test Docker Compose, Playwright) đều pass.
- [PR #72](https://github.com/nhatnhm1405/aoi-platform/pull/72) (#17), commit `6db013c`: **13/13 check pass**, gồm backend, Docker Compose, pre-commit, Zizmor và bốn shard Playwright. Sau merge, cả năm workflow trên `develop` tại `6b77ba9` đều pass.
- [PR #71](https://github.com/nhatnhm1405/aoi-platform/pull/71) (#18), commit cuối `1ecc69c`: **14/14 check pass**. Commit đầu `d7961dc` lỗi hai test tiêu chí trên HTTP nội bộ vì `crypto.randomUUID()` chỉ có ở secure context; đã thay bằng React ID/counter và thêm test hồi quy. Conflict với #17 được giải bằng cách giữ mã lỗi hai phía, sinh lại SDK từ OpenAPI kết hợp. Sau merge lên `60e4b2f`, cả năm workflow (Backend, Docker Compose, Playwright, Zizmor, Conflict detector) đều hoàn tất thành công, đã xác minh lại khi chốt handoff. Kết quả local cuối: **385 test backend pass**, coverage module phiên **100%** (mục 4.3).

- [PR #68](https://github.com/nhatnhm1405/aoi-platform/pull/68) (#16), commit `74bbf7b`: **13/13 check pass**, gồm pre-commit, Test Backend, Test Docker Compose, Zizmor và bốn shard Playwright. Sau merge, trên `develop` tại `0372d7d`: Conflict detector, Test Backend, Test Docker Compose và Zizmor đã pass; Playwright Tests còn đang chạy lúc kiểm tra. Kiểm thử local: backend 295 test pass; toàn bộ Playwright 50 test pass, sau sửa layout chạy lại nhóm #16 gồm setup và năm test: 6/6 pass (mục 4.3).

- [PR #66](https://github.com/nhatnhm1405/aoi-platform/pull/66) (#15), commit `ec10f60`: **13/13 check pass**, gồm pre-commit, Test Backend, Test Docker Compose, Zizmor và bốn shard Playwright. Sau merge, cả năm workflow trên `develop` tại `dc80081` (Conflict detector, Test Backend, Zizmor, Test Docker Compose, Playwright Tests) đều hoàn tất thành công. Kết quả local: backend 249 test, Playwright 46 test pass; chi tiết ở mục 4.3.

- PR #64 (#14), commit `427642b`: toàn bộ 14 check pass, gồm pre-commit, backend, Docker Compose, Zizmor và Playwright 4 shard. Lần trước `2385b96` thất bại ở Generate Frontend SDK vì chưa sinh client; bước tự push cũng không lấy được token. Đã sinh client và push `427642b`; pre-commit sau đó pass.

- `main` (`bd4940c`): Test Backend, Test Docker Compose pass; Zizmor và pre-commit fail do `validate-control.yml` (đã sửa trên `develop`); Playwright fail.
- `develop` (`151f4b1`, sau merge #47, kiểm tra 16/11 bằng `gh run list`): Zizmor, Test Backend, Test Docker Compose, Conflict detector, Playwright đều pass.
- PR #46 (#9): toàn bộ check pass, gồm pre-commit, Test Backend, Docker Compose, Playwright (4 shard), Zizmor.
- PR #49 (#10, 22/11): 15/15 check pass trên commit cuối `fbc00d2`. Chưa xem CI của `develop` sau merge (`3a217da`).
- PR #52 (#51, 23/11): lần chạy đầu trên `a2a9f01` mọi check pass trừ pre-commit. Hook `typos` báo nhầm hai từ tiếng Việt trong `Prototype/mock.ts`; đã đổi câu hỏi mẫu. PR đã merge vào `develop` ở `3041b1f`.
- PR #54 (#53, 23/11): 13/13 check pass, merge vào `develop` ở `7b0523d`.
- PR #56 (#55, 23/11): 13/13 check pass, merge vào `develop` ở `5a3773a`.
- PR #59 (#12, 30/11): 13/13 check pass, merge vào `develop` ở `5d82d8a`.
- PR #60 (#13, 30/11): lần đầu trên `29874f6` Playwright shard 3 fail vì `--fail-on-flaky-tests`: `createUser` trả 422 rồi lần thử lại thì qua. Nguyên nhân: `randomPassword()` (`Math.random().toString(36)`) đôi khi ngắn hơn 8 ký tự; `/private` cũ không kiểm tra độ dài, `POST /users` thì có. Sửa ở `0c9af46` (mật khẩu ngẫu nhiên luôn 16 ký tự, email lấy từ `crypto.randomUUID()`), sau đó 13/13 check pass; merge vào `develop` ở `5aec18e`.
- `develop` (`5a3773a`, 23/11): Test Backend, Test Docker Compose, Zizmor, Conflict detector pass; Playwright fail ở lần 1 do 1 test chập chờn của template: `user-settings.spec.ts:224` "Selected mode is preserved across sessions" hết 30 giây chờ nút `dark-mode`, chạy lại trong cùng lượt thì đạt, nhưng CI dùng `--fail-on-flaky-tests`. PR #56 không sửa frontend; 4 lần chạy trước trên `develop` đều pass. Chạy lại lần 2 đạt (23/11) nên mọi check đã xanh; chưa sửa test, có thể lỗi lại.
- `develop` (`d160f23`, sau PR #57, 23/11): Test Backend, Test Docker Compose, Zizmor, Conflict detector, Playwright đều pass (Playwright chỉ chạy 16 giây vì PR không sửa frontend).
- `develop` (`b34d460`, sau PR #58, 23/11): 5 check đều pass, gồm Playwright.
- `develop` (`5aec18e` sau PR #60 và `a22a74a` sau PR #61, 30/11): cả hai lần 5 check đều pass, gồm Playwright.
- Lỗi Playwright cũ (repo private, `dorny/paths-filter` không fetch được) đã sửa trong Sprint 0: job `changes` checkout `fetch-depth: 0`, `base: github.ref_name`, thêm quyền `pull-requests: read`.
- Chưa có lần chạy pre-commit trên `develop` để xác nhận đã xanh (workflow này chạy theo pull request).

## 3. Frontend

### 3.1 Hiện trạng

- Stack: React 19, TypeScript, Vite, TanStack Router/Query, Tailwind v4, Radix/shadcn, bun. Client API sinh bằng `@hey-api/openapi-ts`.
- Phần template: login, `_layout` (index, admin, settings; Items đã gỡ ở #8) cần đăng nhập. Từ #11 chỉ đăng xuất khi gặp 401 (403 giữ phiên) và `utils.ts` đọc được lỗi `{code, message}`. Test Playwright trong `frontend/tests/` là của template, thêm test vai trò ở #12; chưa có test cho prototype.
- Từ #12 (`src/lib/auth.ts`): `_layout` đọc `/auth/me` (cache 30 giây) và đưa `currentUser` vào route context; route giới hạn vai trò dùng `requireRole(context.currentUser, ...)`, menu khai báo `roles` trong `AppSidebar.tsx`. Admin thấy Dashboard và Users, HR thấy Dashboard; mỗi issue M2 tự thêm mục của mình. Trang và test signup, recover/reset password đã gỡ.
- Từ #13: trang `/admin` (menu Users) tạo, sửa tài khoản theo `role` (chọn Admin/HR bằng `components/Admin/RoleField.tsx`), không sửa email, đặt lại mật khẩu bằng ô Reset Password; bảng chỉ hiện tài khoản đang hoạt động, lấy tối đa 200 dòng. Settings chỉ còn My profile (đổi tên, email chỉ đọc) và Password; tab Danger zone đã gỡ (từ #12 tab này hiện cho Admin nhưng backend trả 403). Playwright tạo user qua `POST /users` bằng Admin (`tests/utils/api.ts`), không còn `/private`; `tests/utils/random.ts` sinh mật khẩu 16 ký tự để qua kiểm tra tối thiểu 8 ký tự của API.
- Đổi tên AOI (issue #9, PR #46, merge 16/11): tiêu đề HTML "AOI - AI Online Interview Platform", tiêu đề trang `... - AOI`, footer `AOI - {năm}` (bỏ 3 link mạng xã hội của FastAPI), alt logo "AOI", bỏ link icon `/vite.svg` không tồn tại. Backend/email không sửa vì đã lấy tên từ `PROJECT_NAME`.
- Còn lại sau #9, người dùng duyệt để ngoài phạm vi, **chưa tạo issue**: ảnh logo FastAPI (`public/assets/images/fastapi-*.svg`) và `favicon.png`; tên template trong `frontend/README.md`, `backend/README.md`, `development.md`, `deployment*.md`, `.vscode/launch.json`. `react-icons` không còn được import nhưng vẫn trong `package.json`.
- `README.md` ở root đã thay bằng bản AOI 10 dòng (PR #61, người dùng yêu cầu 30/11, không có issue). Ảnh chụp màn hình của template trong `img/` không còn được dùng, chưa xóa.
- Ngoài quản trị tài khoản, đã có Job Positions (#14), Candidates (#15), Question Bank (#16, sinh/duyệt AI ở #17) cấu hình phiên nháp (#18) và mở phiên/lấy link (#19). Danh sách phiên (#20) và màn hình Candidate vào bằng link (#22) đã có; sửa/hủy phiên (#33), kiểm tra thiết bị và phòng phỏng vấn thật (#24, #25) chưa triển khai. Prototype Candidate xem mục 3.2.

- Issue #14 (PR #64): trang `/job-positions` cho Admin và HR xem danh sách, tìm kiếm và lọc trạng thái; HR thêm, sửa, đổi trạng thái và xóa. Trang hiện gọi API qua Axios riêng; SDK sinh tự động đã được cập nhật nhưng trang chưa dùng SDK đó. Chưa kiểm thử giao diện trực tiếp hoặc có Playwright riêng cho #14.

- #15 (PR #66, đã merge vào `develop`): trang `/candidates` và menu Candidates cho Admin/HR; tìm theo tên/email, lọc vị trí/trạng thái, phân trang 50 dòng, xem chi tiết và tóm tắt phiên. HR thêm/sửa/xóa mềm; Admin chỉ đọc. Dùng SDK sinh lại từ OpenAPI. Form chỉ chọn vị trí mở khi thêm/chuyển, khóa vị trí khi đã có phiên; lỗi nghiệp vụ hiện trong dialog. Dropdown vị trí tải đủ các trang API, không giới hạn ở 200 vị trí đầu. `_layout.tsx` thêm `min-w-0` cho SidebarInset để bảng cuộn trong trang; đã xem ảnh desktop và mobile 390px, không tràn ngang, không có lỗi JavaScript. CV chỉ hiện có/chưa có trong chi tiết; upload/download vẫn thuộc #31.

- #16 (PR #68, đã merge vào `develop`): trang `/questions` và menu Question Bank cho Admin/HR; tìm nội dung/kỹ năng, lọc kỹ năng chính xác (không phân biệt hoa thường), câu dùng chung/vị trí, độ khó, trạng thái, nguồn; phân trang 50 dòng. HR thêm/sửa, archive qua form, xóa mềm; Admin chỉ đọc. Form và chi tiết có nội dung/tiêu chí đầy đủ, SDK sinh lại từ OpenAPI. Dropdown vị trí tải hết các trang, gồm cả vị trí đóng; vị trí đã xóa hiện "Unavailable position" và vẫn sửa được các trường khác khi không đổi vị trí. Đã sửa nội dung dài không khoảng trắng tràn trong dialog; có test mobile 390px.

- #17 (PR #72, đã merge vào `develop`): Question Bank có Generate AI questions (vị trí, 1–10 câu, kỹ năng/độ khó tùy chọn), lọc về bản nháp AI của vị trí sau khi tạo; sửa/xóa qua dialog #16 và duyệt từng câu qua dialog Approve. Admin chỉ đọc. Chặn gửi/đóng dialog khi đang tạo; lỗi giữ input để thử lại. Xung đột duyệt làm mới danh sách. Nút hành động xuống dòng khi thiếu chỗ; SDK đã sinh lại.

- #18 (PR #71, đã merge): từ chi tiết Candidate, HR tạo nháp và vào `/sessions/$sessionId` để sửa cấu hình, chọn/sắp xếp câu hỏi, chỉnh tiêu chí/trọng số; có link mở lại từ lịch sử phiên của Candidate. Admin chỉ đọc, UI chỉ sửa `draft`. Bộ chọn tải hết các trang câu `active` dùng chung/cùng vị trí, gồm câu AI đã duyệt. Gợi ý theo skill cần xác nhận trước khi thay tiêu chí đang chỉnh, không tự lưu; lưu phần khác không xóa chỉnh sửa tiêu chí chưa lưu. Dùng React `useId`/counter cho khóa phần tử để chạy trên HTTP nội bộ. SDK đã sinh lại sau tích hợp #17; mobile 390px với nội dung dài không tràn ngang. Nút mở phiên/lấy link thêm ở #19.

- #19 (PR #73, đã merge): trang `/sessions/$sessionId` có nút Open session (phiên `draft`) và Reissue link (phiên `open`, hỏi xác nhận vì link cũ hết hiệu lực), chỉ HR thấy. Link hiện trong ô chỉ đọc, chọn khi focus; Copy link dùng clipboard, lỗi clipboard (HTTP nội bộ) thì báo tự copy. Lỗi `SESSION_NOT_READY` liệt kê từng điều kiện. Mọi lỗi mở/cấp lại đều tải lại chi tiết phiên (sửa ở `41ca30e`: bản đầu gọi `refetch()` trên body lỗi do trùng tên biến, gây `TypeError` và trang giữ trạng thái cũ). Link chỉ có trong state của trang, tải lại thì mất; HR cấp lại khi cần. SDK sinh lại.

- #20 (PR #75, đã merge): trang `/sessions` và menu Sessions cho Admin/HR: ứng viên, vị trí, trạng thái, tiến độ `x/y`, bắt đầu, kết thúc, đánh giá, kết luận, link sang chi tiết phiên. Lọc trạng thái và vị trí, 50 dòng mỗi trang; dropdown vị trí tải hết các trang. Test ở file riêng `tests/session-list.spec.ts`.

- #22 (PR #76, đã merge): route công khai `/join/$token` (`routes/join.$token.tsx`, `components/Candidate/parts.tsx`), gọi `GET /candidate/session` với header `X-Session-Token`. Mỗi trạng thái một màn hình: không hợp lệ, đã hủy, hết hạn, đã hoàn thành, chưa đến giờ, đang làm (còn bao lâu), sẵn sàng. Màn hình xác nhận chỉ hiện tên, email, vị trí; nút Confirm chỉ chuyển bước ở frontend, không gọi API (bước kiểm tra thiết bị thuộc #24). Không thử lại khi `INVALID_TOKEN`; trang đặt `referrer no-referrer`. `main.tsx`: callback `auth` chỉ trả JWT khi `scheme === "bearer"` (không gửi JWT của HR sang API Candidate), handler 401 toàn cục bỏ qua `INVALID_TOKEN` để không đăng xuất HR. Test `tests/join.spec.ts` (10 test). Prototype `/prototype/*` vẫn giữ.

### 3.2 Prototype Candidate

- Mock giao diện luồng Candidate vào phỏng vấn, dữ liệu giả, không gọi backend. Mục đích suy ra từ code; phiên làm prototype không để lại handoff.
- File: `frontend/src/routes/prototype.tsx`, `frontend/src/routes/prototype/{index,join.$token,confirm,check,interview,complete}.tsx`, `frontend/src/components/Prototype/{mock.ts,parts.tsx,VoiceOrb.tsx}`; token màu và keyframes trong `index.css`.
- Luồng: `/prototype` → `/prototype/join/demo` → `confirm` → `check` → `interview` → `complete`. Token `demo` hợp lệ, `expired` hết hạn, khác là không hợp lệ.
- Từ #51, `interview` có công tắc Mock/Live. Live thu micro thật, gọi `/api/v1/dev/ai/*`, phát TTS thật và hiện bảng thời gian (file `useLiveInterview.ts`, `TimingTable.tsx`, `wav.ts`). Trình duyệt đổi ghi âm sang WAV 16 kHz mono. Không lưu gì; chỉ để đo, bỏ hoặc thay khi làm luồng phỏng vấn thật. Từ #53 có nút "Use sample answer" (câu trả lời mẫu được đọc thành âm thanh, không phát ra loa, rồi gửi như bản ghi mic) và bảng thời gian ghi nhà cung cấp TTS.
- Giới hạn của Mock: "ghi âm" chỉ là timer, transcript và câu hỏi là giả; state phỏng vấn chỉ trong `useState`, reload ở `interview` quay về câu 1.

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

- Backend xuất phát từ template `fastapi/full-stack-fastapi-template`, đã phân lớp (nhánh `feature/7-backend-layering`, giữ lại, không xóa) (issue #7, PR #43, CI pass hết, người dùng đã merge vào `develop` 16/11 ở `8ac846b`; issue đã đóng).
- Stack: Python >=3.14, FastAPI, SQLModel (giữ, người dùng chốt 16/11), Psycopg, PostgreSQL, Alembic (`backend/app/alembic/`), uv.
- Phân lớp (quy ước ở `backend/README.md`): `api/routes/` (router), `schemas/`, `models/`, `services/`, `repositories/`; DI nối trong `api/deps.py` (Session → Repository → Service). `models.py` và `crud.py` đã bỏ. Repository dùng `list_page` (không đặt tên `list` vì che kiểu `list[...]` trong class, `ty` báo lỗi). Service raise `HTTPException` trực tiếp.
- Issue #8 (nhánh `feature/8-db-v02-models`, PR #45, người dùng merge vào `develop` 16/11 ở `b673907`; issue đã đóng): 10 bảng và 9 enum DB v0.2 là model SQLModel (`models/`, mixin audit ở `models/base.py`, enum ở `models/enums.py`); một migration `0001` thay 5 migration của template (DB local cũ phải tạo lại). Template Items đã gỡ cả backend và frontend (chuyển từ #9 sang #8, người dùng duyệt 16/11; đã sửa tiêu chí và comment trên issue).
- `users` theo DB v0.2 (`password_hash`, `role` admin/hr, audit, unique `lower(email)` cho dòng chưa xóa). Từ #13 API user dùng `role` và `deleted_at` (bỏ `is_superuser`, `is_active` khỏi API); `User.is_active` vẫn là property (`deleted_at IS NULL`) cho kiểm tra đăng nhập. Xóa user là xóa mềm. Phân quyền Admin/HR ở backend có từ #11; Candidate để M3.
- Health check: `GET /api/v1/utils/health-check/` chạy `SELECT 1`, trả 200 `{"status": "ok", "database": "ok"}` hoặc 503 `{"status": "error", "database": "unavailable"}` (body 503 là đề xuất của agent, spec chưa quy định).
- Issue #10 (nhánh `feature/10-ai-adapter`, PR #49, người dùng merge vào `develop` 22/11 ở `3a217da`): lớp AI services ở `backend/app/services/ai/`, là chỗ duy nhất gọi Gemini.
  - Interface `AIService` gồm `transcribe` (STT), `synthesize_speech` (TTS), `suggest_questions` (từ JD, UC-09), `rephrase_question`, `decide_follow_up`, `evaluate`. Hai lỗi để service khác bắt: `AIUnavailableError`, `AIInvalidResponseError`. Việc đổi sang mã HTTP 502 (`AI_UNAVAILABLE`, `STT_UNAVAILABLE`, `TTS_UNAVAILABLE`) để cho các issue endpoint.
  - `GeminiAIService` (SDK `google-genai` 1.75.0): key chỉ từ settings (`SecretStr`); timeout và số lần thử lại theo từng việc (#51, xem dưới); thử lại chỉ khi 5xx, 429, lỗi mạng hoặc timeout; LLM trả JSON có kiểm tra cấu trúc; TTS một giọng `Kore`, PCM bọc thành WAV; mỗi lần gọi ghi log độ trễ và số token, không ghi nội dung.
  - Model mặc định chốt sau spike: `gemini-3.5-flash-lite` (STT/LLM), `gemini-3.8-flash-lite-tts` (TTS). `gemini-2.5-flash` trả 404 với key mới.
  - `FakeAIService` là mặc định (`AI_PROVIDER=fake`), không cần mạng; mọi test dùng bản này. `AIServiceDep` ở `api/deps.py`; endpoint demo #51 và API đề xuất câu hỏi #17 dùng.
  - Cách hiểu "sinh câu hỏi" gồm diễn đạt lại câu gốc và đề xuất câu từ JD (ghi ở mục Deviations của PR).

- Issue #51 (nhánh `feature/51-ai-voice-demo`, PR #52, merge vào `develop` 23/11 ở `3041b1f`): demo giọng nói và giới hạn AI. Quyết định người dùng duyệt 23/11:
  - Giới hạn mỗi lần gọi: STT 8 giây / thử lại 1 (`AI_STT_*`); diễn đạt lại và hỏi thêm 5 giây / 1 (`AI_QUESTION_*`); TTS 8 giây / 1 (`AI_TTS_*`); chấm điểm và đề xuất câu hỏi 20 giây / 2 (`AI_TIMEOUT_SECONDS`, `AI_MAX_RETRIES`, giữ nguyên).
  - Gemini từ chối (400) deadline dưới 10 giây và SDK mặc định gửi timeout làm deadline. Adapter gửi `X-Server-Timeout` tối thiểu 10 và tự cắt sớm ở phía mình.
  - Thêm tiêu chí về im lặng vào #51: `may_contain_speech` (`services/ai/audio.py`) chặn WAV 16-bit im lặng, chỉ có ồn đều hoặc quá ngắn trước khi gọi Gemini; `transcribe` trả chuỗi rỗng (spec: `STT_EMPTY`). Định dạng khác (webm...) và tiếng ồn to, không đều vẫn tới Gemini.
  - Endpoint demo `POST /api/v1/dev/ai/speak` và `/turn` chỉ đăng ký khi `FASTAPI_ENV=development`; không thuộc API spec.

- Issue #53 (nhánh `feature/53-vieneu-tts`, PR #54, merge vào `develop` 23/11 ở `7b0523d`): thử VieNeu-TTS cho demo Live.
- Issue #55 (nhánh `feature/55-vieneu-main-tts`, PR #56, merge vào `develop` 23/11 ở `5a3773a`): **người dùng chốt 23/11 dùng VieNeu-TTS làm TTS chính**, thay "Gemini cho TTS" ở kiến trúc v2. Gemini vẫn làm STT, câu hỏi, chấm điểm.
  - `AI_TTS_PROVIDER` (`vieneu` mặc định từ #55 / `gemini`; đổi xong phải khởi động lại backend), `VIENEU_URL`, `VIENEU_VOICE` (mặc định "Hải Đăng"); chỉ có tác dụng khi `AI_PROVIDER=gemini`. `VieNeuAIService` (`services/ai/vieneu.py`) chỉ thay TTS, việc khác chuyển cho Gemini. Giới hạn 8 giây / thử lại 1, riêng lỗi không kết nối được thì không thử lại; lỗi thì hiện chữ, không tự chuyển sang Gemini.
  - `compose.vieneu.yml` (cần GPU NVIDIA) là file thêm vào `compose.yml`, `compose.override.yml`; backend nối hai mạng, không cần `docker network connect`. Không có file này thì phần còn lại vẫn chạy. Dùng file ở `D:/App/VieNeu` (`VIENEU_HOME`), không tải gì, mạng không có internet, không khởi động nếu sai phiên bản model hoặc sai bất kỳ gói nào trong 102 gói ở `scripts/vieneu_requirements.txt` (ghim phiên bản, chưa ghim mã băm).
  - `scripts/vieneu_server.py`: máy chủ nhỏ tự viết, tạo cả câu một lần và gộp các yêu cầu đến cùng lúc. Máy chủ có sẵn của VieNeu phát theo thời gian thực nên chậm hơn (1,1–3,6 giây mỗi câu).

- Issue #11 (nhánh `feature/11-role-permissions`, 23/11): kiểm tra vai trò ở backend.
  - `require_role(*roles)` và `AdminUser` ở `api/deps.py`, thay `get_current_active_superuser`. Hai vai trò không bao gồm nhau: endpoint cả hai cùng đọc dùng `require_role(UserRole.admin, UserRole.hr)`.
  - `core/errors.py`: `AppError` trả `{"detail": {"code", "message"}}` theo API spec. Thiếu hoặc sai token, user không tồn tại hoặc đã xóa mềm: 401 `NOT_AUTHENTICATED` (cùng một nội dung); sai vai trò: 403 `FORBIDDEN_ROLE`. Mã lỗi mới thêm vào `ErrorCode` khi endpoint đầu tiên cần.
  - Token có `sub` không phải UUID (ví dụ token đặt lại mật khẩu, ký cùng khóa) trả 401.
  - `tests/api/test_permissions.py`: ma trận vai trò; một test yêu cầu mọi endpoint phải đăng nhập, trừ danh sách công khai `PUBLIC_OPERATIONS`.
  - Lỗi quản lý user đã có `code` từ #13; riêng `DELETE /users/{id}` còn lỗi dạng template, để #30.

- Issue #12 (nhánh `feature/12-role-login`, PR #59, merge vào `develop` 30/11 ở `5d82d8a`; issue đã đóng): đăng nhập theo vai trò. Người dùng duyệt 23/11: một lỗi chung, gỡ khôi phục mật khẩu, giữ `/private` đến #13, menu như mục 3.1; tiêu chí trên issue đã sửa kèm comment.
  - `POST /auth/login` và `GET /auth/me` (`api/routes/auth.py`) thay `/login/access-token`, `/login/test-token`. JWT có thêm `role`, nhưng quyền vẫn theo vai trò trong DB ở mỗi request.
  - Email không có, sai mật khẩu, tài khoản vô hiệu hóa: cùng 401 `INVALID_CREDENTIALS`. `authenticate` kiểm tra `deleted_at` sau mật khẩu để thời gian trả lời như nhau.
  - Đã gỡ signup, khôi phục mật khẩu, email template, setting `EMAIL_RESET_TOKEN_EXPIRE_HOURS`, biến `MAILPIT_HOST` (chỉ test khôi phục mật khẩu dùng). Người quên mật khẩu phải nhờ Admin đặt lại. (Email tài khoản mới cũng đã gỡ ở #13; Mailpit giờ chỉ còn cho `POST /utils/test-email/`.)
  - Frontend: đăng nhập sai không tải lại trang nên giữ thông báo lỗi; đăng xuất xóa cache để người dùng sau trong cùng tab không thấy menu cũ.

- Issue #13 (nhánh `feature/13-admin-manage-users`, PR #60, merge vào `develop` 30/11 ở `5aec18e`; issue đã đóng): Admin quản lý tài khoản theo API spec 3.2. Người dùng duyệt 30/11 (tiêu chí trên issue đã sửa kèm comment):
  - `GET /users` lọc `role`, `q` (email, họ tên, không phân biệt hoa thường, `%` `_` hiểu theo nghĩa đen), `include_deleted` (mặc định `false`); `limit` mặc định 50, tối đa 200. `GET/PATCH /users/{id}` chỉ Admin; tài khoản đã vô hiệu hóa trả 404 `NOT_FOUND`.
  - `POST /users` nhận `{email, full_name, role, password}`. Email trùng một tài khoản đang hoạt động (không phân biệt hoa thường): 409 `EMAIL_TAKEN`; email của tài khoản đã vô hiệu hóa dùng lại được. Hai yêu cầu cùng lúc: unique index chặn, repository đổi lỗi đó thành `EmailTakenError`, service trả `EMAIL_TAKEN`.
  - `PATCH /users/{id}` nhận `{full_name?, role?, password?}`, không đổi email; Admin tự đổi vai trò của mình: 409 `CANNOT_MODIFY_SELF` (giữ nguyên vai trò thì được).
  - Tự phục vụ: chỉ còn `PATCH /users/me` (đổi tên) và `PATCH /users/me/password`; đã gỡ `GET /users/me` (dùng `/auth/me`), `DELETE /users/me`, tự đổi email. Đã ghi bổ sung vào API spec 3.2 (repo tài liệu).
  - Đã gỡ `/private`, email tài khoản mới (gửi mật khẩu dạng chữ thường) cùng template `new_account`. Admin tự báo mật khẩu cho người dùng.
  - `DELETE /users/{id}` giữ nguyên cho #30 (lỗi vẫn dạng template, tự xóa mình trả 403 thay vì 409 `CANNOT_MODIFY_SELF` của spec).

- Issue #14 (PR #64, merge `1874ca9`): API `/job-positions` tạo, đọc, sửa, tìm/lọc và xóa mềm. Admin/HR được đọc, chỉ HR được ghi; chặn xóa khi còn candidate chưa xóa với `409 JOB_POSITION_IN_USE`. Model/migration đã có từ #8. Người dùng chốt `candidate_count` để sang #21.

- #15 (PR #66, đã merge vào `develop`): API `/candidates` tạo/đọc/sửa/xóa mềm theo API spec 3.4, Admin đọc và HR ghi; có tìm/lọc/phân trang, `job_position_title`, `has_cv` và danh sách phiên tóm tắt trong chi tiết. Trạng thái suy ra trong SQL, dùng cùng biểu thức cho dữ liệu và bộ lọc: ưu tiên `open`/`in_progress`, sau đó phiên `completed` gần nhất theo `completed_at`, còn lại `new`; bỏ qua phiên đã xóa. Unique index DB v0.2 chặn trùng email không phân biệt hoa thường trong cùng vị trí; service trả `CANDIDATE_DUPLICATE`. Chặn vị trí đóng/đã xóa, đổi vị trí khi đã có phiên và xóa khi có phiên đang mở. Audit được ghi, không trả `*_by` hoặc `cv_file_path`. Không đổi model/migration. Dùng khóa vị trí chung với #14; `JobPositionRepository.get(lock=True)` làm mới object sau khi lấy khóa để không dùng trạng thái cũ trong identity map.
- Người dùng duyệt kế hoạch #15 ngày 30/11, gồm bổ sung xóa mềm và các ràng buộc theo spec vào acceptance criteria; issue đã cập nhật kèm comment giải thích trước khi code. Đổi vị trí là sửa hồ sơ chưa có phiên; ứng tuyển thêm vị trí vẫn tạo hồ sơ mới. Tạo/vận hành phiên và CV ngoài phạm vi #15; #18 nay đã thêm tạo/cấu hình phiên và phối hợp khóa Candidate với sửa/xóa hồ sơ. Luồng vận hành phiên và CV còn thuộc các issue tiếp theo.

- #16 (PR #68, đã merge vào `develop`): API `/questions` gồm list/create/detail/update/delete, quyền Admin/HR đọc và HR ghi. Tạo `source=manual`, mặc định `active`; hỗ trợ `draft/active/archived`, câu dùng chung hoặc gắn vị trí chưa xóa (vị trí đóng vẫn hợp lệ theo spec). Lọc `job_position_id`, `shared`, `skill`, `difficulty`, `status`, `source`, `q`; `q` tìm nội dung/kỹ năng, `%`/`_`/`\` hiểu theo nghĩa đen. Bộ lọc kết hợp bằng AND; `shared=true` cùng một ID vị trí trả danh sách rỗng. Ghi audit, không trả `*_by`; body không được gửi `source` hoặc audit. Xóa mềm trả `409 QUESTION_IN_USE` khi còn liên kết chưa xóa tới phiên chưa xóa ở `draft/open/in_progress`. Không đổi model/migration. Issue #16 đã được cập nhật acceptance criteria và comment lý do theo plan người dùng duyệt, trước khi code.
- #17 (PR #72, đã merge vào `develop`): `POST /questions/ai-suggestions` chỉ HR; lấy JD từ DB, count 1–10 mặc định 5, skill/difficulty tùy chọn. Adapter Fake/Gemini/VieNeu nhận thêm tham số tùy chọn, lời gọi cũ vẫn dùng được. Validate cả lô rồi lưu một transaction với `source=ai`, `status=draft` và audit; lỗi AI/sai cấu trúc/sai số câu trả 502 `AI_UNAVAILABLE`, JD trống trả 409 `JOB_DESCRIPTION_EMPTY`. Không giữ khóa vị trí trong lúc gọi AI; lấy khóa và kiểm tra vị trí chưa xóa trước khi lưu. Vị trí đóng vẫn được dùng như #16. `POST /questions/{id}/approve` khóa câu, chỉ `draft` → `active`, khác trả 409 `INVALID_STATUS`; sửa/xóa tái sử dụng #16. `replace_drafts=true` trả 422, regenerate để #32. Không đổi model/migration. Acceptance criteria và comment lý do trên issue đã cập nhật theo plan được duyệt trước khi code.
- #18 (PR #71, đã merge): thêm router/schema/service/repository và DI cho `POST /sessions`, `GET/PATCH /sessions/{id}`, `PUT /sessions/{id}/questions`, `PUT /sessions/{id}/criteria`, `POST /sessions/{id}/criteria/suggestions?source=questions`. Admin/HR đọc, chỉ HR ghi. Tạo `draft`, suy ra vị trí từ Candidate; chặn hồ sơ/vị trí đã xóa và vị trí đóng. Kiểm tra số dương theo giới hạn PostgreSQL, thời gian có múi giờ và khung giờ hợp lệ. Chỉ chọn câu `active` chưa xóa, dùng chung/cùng vị trí; cấm trùng ID, giữ `order_no`. Thay bộ câu hỏi/tiêu chí nguyên tử; xóa mềm và khôi phục liên kết câu từng gỡ theo khóa chính hiện có. Gợi ý từ skill khác nhau, chia trọng số bằng Decimal và cộng phần dư vào tiêu chí đầu, không ghi DB. Draft lưu tổng khác 100 được; `open` yêu cầu tổng 100. Ghi audit, trả `weight_total`, không lộ hash token; ngoài `draft/open` trả `SESSION_LOCKED`. Không đổi model/migration.
- #19 (PR #73, đã merge): `POST /sessions/{id}/open` (`draft` → `open`) và `POST /sessions/{id}/link` (chỉ `open`), chỉ HR, trả `{join_url, session}` kèm `Cache-Control: no-store`; trạng thái khác trả 409 `INVALID_STATUS`.
  - Điều kiện mở, thiếu điều kiện nào thì liệt kê trong `errors` của 409 `SESSION_NOT_READY`: có ít nhất 1 câu; `question_count` ≤ số câu đã chọn; mọi câu `active`, chưa xóa, dùng chung hoặc cùng vị trí; tổng trọng số = 100; `available_until` (nếu có) ở tương lai. Ứng viên đã xóa trả 404. Vị trí `closed` không chặn mở (spec mục 7 quy tắc 1). Hiện tại không có tiêu chí và tổng khác 100 cùng một thông báo.
  - Khóa theo thứ tự Candidate → phiên → vị trí → Question (ID ổn định), khớp #15–#18. Test xác nhận: open chờ khi câu bị archive/chuyển vị trí (→ `SESSION_NOT_READY`) và khi ứng viên bị xóa (→ 404); xóa ứng viên chờ open rồi trả `CANDIDATE_HAS_ACTIVE_SESSION`.
  - Token `secrets.token_urlsafe(32)`, DB chỉ lưu SHA-256 hex (`access_token_hash`, unique). Link `{FRONTEND_HOST}/join/{token}` chỉ trả lúc mở và cấp lại; cấp lại ghi đè hash. `GET /sessions/{id}` chỉ có `has_link`.
  - Hết hạn (spec 5.2): phiên `open` quá `available_until` chuyển `expired`, không tạo đánh giá. Kiểm tra khi đọc/ghi một phiên (`_get` của service: chi tiết, PATCH/PUT, gợi ý tiêu chí) và khi cấp lại link; ghi thì trả `SESSION_LOCKED`, cấp lại trả `INVALID_STATUS`. Vòng quét `asyncio` trong lifespan (`app/main.py`, `expire_sessions`) mỗi `SESSION_SWEEP_INTERVAL_SECONDS` (mặc định 60), `UPDATE` có điều kiện `status=open`, không đụng `in_progress`.
  - Điểm nhỏ còn lại (ghi ở Risks của PR, chưa sửa): vòng quét ghi thẳng bằng `engine` trong `main.py`, không qua service/repository, và chạy ở mọi process; nhánh hết hạn khi cấp lại không ghi `updated_at`/`updated_by`. `GET /sessions` (#20) phải kiểm tra hạn khi đọc. Luồng Candidate dùng token thuộc #22; khi bắt đầu phiên (#24) phải kiểm tra lại điều kiện như lúc mở.
- #18 phối hợp khóa với #15–#17: tạo phiên khóa Candidate rồi vị trí; chọn câu khóa vị trí trước, sau đó khóa Question theo ID ổn định và đọc lại dữ liệu. Test tích hợp xác minh AI draft bị chặn, duyệt active thì chọn được, câu đang dùng không xóa được. #19 và luồng bắt đầu phiên phải giữ quy ước khóa, kiểm tra lại câu hỏi; `question_count` không vượt số câu đã chọn và tổng trọng số = 100 là điều kiện mở phiên. Regenerate câu AI vẫn thuộc #32.

- #20 (PR #75, đã merge, phiên khác): `GET /sessions/` cho Admin/HR, mới nhất trước, `skip`/`limit` (mặc định 50, tối đa 200), lọc `status`, `job_position_id`, `candidate_id`, `hr_decision`, `evaluation_status` (AND). Tiến độ = lượt gốc đã trả lời / `question_count`, kèm `answered_total`; đếm bằng một truy vấn gộp. Trước khi liệt kê, `InterviewSessionRepository.expire_due` chuyển các phiên `open` quá hạn sang `expired` (không đụng `in_progress`). Ẩn phiên đã xóa mềm; phiên của ứng viên đã xóa vẫn hiện. `_ends_at` dùng chung cho chi tiết và danh sách. Không đổi model/migration.
- #22 (PR #76, đã merge): `GET /candidate/session` (router `api/routes/candidate.py`, service/repository/schema `candidate_access`), xác thực bằng header `X-Session-Token` (`APIKeyHeader`, `scheme_name=CandidateSessionToken`), trả `Cache-Control: no-store`.
  - Tra SHA-256 của token trong `access_token_hash`. 401 `INVALID_TOKEN` khi thiếu token, dài hơn 128 ký tự, không khớp, phiên `draft`, phiên hoặc ứng viên đã xóa mềm.
  - Trả `access_state`: `cancelled`, `expired`, `completed` (kèm tiến độ), `not_yet_open`, `ready`, `in_progress` (kèm `remaining_seconds`), cùng `server_time`; API trả đủ trường spec 4.1, màn hình chỉ dùng một phần.
  - Phiên `open` quá `available_until` được chuyển `expired` bằng `UPDATE` có điều kiện trong repository riêng (người dùng chốt không sửa `_get` hay vòng quét của #19/#20 để tránh xung đột).
  - `in_progress` quá `ends_at` + `ANSWER_GRACE_SECONDS` (config mới, mặc định 30) trả `completed` nhưng **không ghi DB**; đóng phiên thật thuộc #24.
  - Không đổi model/migration. Thêm mã lỗi `INVALID_TOKEN` vào `core/errors.py`.

### 4.2 Task đang hướng tới

- "Backend Project Initialization" đã đạt đủ 5 tiêu chí qua #7 và việc environment 15/11 (xem `project-context.md` mục 6 và mục 4.3 dưới đây).
- **M0 Setup xong (23/11):** 10/10 issue đã đóng (#5, #7, #8, #9, #10, #39, #41, #51, #53, #55), milestone đóng theo yêu cầu người dùng. Riêng tiêu chí "vòng mic thật" của #55 chưa đạt (mục 4.4).
- M1 Auth and roles: #11 merge 23/11, #12 merge 30/11 (PR #59), #13 merge 30/11 (PR #60). Còn #30 khóa và khôi phục tài khoản, xong thì M1 hoàn tất.

### 4.3 Đã kiểm tra

- #22 (`243f0ba`, phiên Claude): Docker uv image Python 3.14 + PostgreSQL 18 tạm (`aoi22`), `AI_PROVIDER=fake`. `pytest tests/` → **420 passed** (19 test mới trong `test_candidate_access.py`), coverage module mới 99%. `ruff`, `mypy app tests`, `ty check app` sạch; `alembic check` không có thay đổi. Frontend: `bun install` (cache ở ổ D), `bun run build` pass, Biome sạch trên file viết tay; Playwright bằng Chrome có sẵn, production preview, API riêng: **74/74 pass**. Bỏ thử guard đăng xuất ở `main.tsx` thì test fail. `tsc --noEmit` trên tsconfig đầy đủ vẫn báo lỗi `.at()` có sẵn ở `tests/sessions.spec.ts:257` (có từ trước trên `develop`). Sau khi giải conflict (`585604e`) không chạy lại test ở local; CI PR 13/13 pass.
- #22 demo Live với VieNeu (09/12, chỉ prototype `/prototype/interview`): TTS khoảng 0,8 giây, STT khoảng 1,8 giây, hỏi thêm khoảng 0,7 giây, tới câu hỏi tiếp khoảng 3,5 giây. Lần gọi STT đầu lỗi `ConnectError` một lần, các lượt sau bình thường.
- #20 (theo mô tả PR #75, phiên này không chạy lại): backend **416 passed** (15 test mới), coverage router/repository 100%; Playwright toàn bộ **67/67 pass**.

- #19 commit cuối `41ca30e` (30/11, phiên Claude): image uv Python 3.14 + PostgreSQL 18 tạm trên mạng `aoi19fix`, không publish cổng, `AI_PROVIDER=fake`, venv `aoi10-venv` theo `uv.lock`. `pytest tests/ -q` → **401 passed**; `test_session_links.py` → **16 passed** (8 test mới: hết hạn khi đọc/ghi/cấp lại mà không chạy vòng quét trước, Admin cấp lại bị 403, ba tình huống khóa đồng thời ở mục 4.1). `ruff check`, `ruff format --check`, `mypy app tests`, `ty check app` sạch. Không chạy `alembic check` (không đổi model). Frontend **không kiểm được ở local**: `node_modules` ở checkout chính thiếu nhiều gói (Biome, TanStack, axios, `@types/node`), không cài thêm; tsc/Biome/Playwright chỉ được xác nhận qua CI PR #73 (mục 2), gồm test UI mới cho trang cũ sau xung đột mở phiên.
- #19 commit đầu `3d6f8a9` (phiên Codex, theo mô tả PR ban đầu, phiên này không chạy lại): 387 test backend pass trước khi thêm sáu test cuối, nhóm link phiên 8/8; production build, Playwright setup và hai test #19 pass; Ruff, mypy, ty, Biome, `alembic check` pass.
- Lỗi khi chạy test #19: lượt đầu test mới dùng hash token cố định, trùng unique `access_token_hash` và làm hỏng session DB dùng chung của pytest (hàng loạt test khác fail theo); đã đổi sang hash ngẫu nhiên. Test dùng chung session `db` nên một lỗi flush có thể kéo theo nhiều test không liên quan.
- #18 sau tích hợp #17 (commit `1ecc69c`, 30/11): Compose `aoi18` riêng, Python 3.14/PostgreSQL 18, không publish cổng Docker, `AI_PROVIDER=fake`. `python -m coverage run -m pytest tests/ -q` → **385 passed**, bốn module phiên coverage **100%**. Test gồm quyền/validation/audit, thay/đổi thứ tự/chọn lại câu, rollback DB, tiêu chí và chia phần dư, trạng thái khóa; cạnh tranh sửa/xóa/chuyển vị trí Candidate/Question, hai lần thay bộ câu và AI draft → duyệt → chọn → chặn xóa. `mypy app tests`, `ty check app`, Ruff check/format sạch; `alembic check` không có thay đổi.
- #18 frontend: SDK kết hợp sinh lại, `bun run build` (TypeScript + Vite), TypeScript và Biome pass. Trước tích hợp: Playwright local bằng Chrome **56/56 pass**, năm test phiên bao phủ HR tạo/sửa/tải lại/mở lại, Admin chỉ đọc, lỗi/thử lại, mobile dài và phân trang câu hỏi quá 200 dòng. CI đầu phát hiện lỗi `randomUUID` trên HTTP; bản cuối có test Playwright tắt API này và **bốn shard CI đều pass**. Kiểm tra production bundle trên origin HTTP thật với API giả: **1/1 pass**, xác nhận `isSecureContext=false`, không có `randomUUID` nhưng thêm/gợi ý tiêu chí vẫn được, không có lỗi JavaScript. Đã xem ảnh desktop/mobile, không tràn ngang. Không gọi AI thật, không sửa `.env`, dependency host hay config Playwright chính.

- #17 (`feature/17-ai-question-suggestions`, 30/11): backend dùng image uv Python 3.14 và PostgreSQL 18 riêng, dependency theo `uv.lock` của workspace (`uv sync --frozen --package app --offline`), `AI_PROVIDER=fake`. `pytest tests/ -q` → **321 passed**, hai deprecation warning từ Starlette/httpx và google-genai như trước. Test mới bao phủ count 1/10/default, lifecycle/audit, quyền, JD rỗng, request không hợp lệ, AI lỗi/sai số câu/nội dung trắng, vị trí bị xóa trong lúc gọi AI và rollback khi batch ghi DB thất bại. `mypy app tests`, `ty check app`, `ruff check app tests`, `ruff format app tests --check` sạch; `alembic check` không có thay đổi. Sau bổ sung assertion adapter VieNeu, chạy lại nhóm suggestions + AI: **100 passed**.
- #17 frontend: `bun run build`, `bunx tsc --noEmit`, Biome trên bốn file viết tay sạch. Nhóm câu hỏi cũ/mới cùng setup: **12/12 passed**; toàn bộ Playwright qua Chrome có sẵn, 1 worker, API/DB riêng và **production preview**: **57/57 passed**, không retry. Sáu test mới gồm lifecycle sinh/sửa/duyệt/xóa, pending/lỗi AI/thử lại, sửa JD rỗng rồi thử lại, xung đột duyệt thật, Admin chỉ đọc và dialog mobile với nội dung dài. Đã xem ảnh 1280px/390px, dialog không tràn ngang, các nút hành động xuống dòng để hiển thị đủ. Ảnh ở `frontend/test-results/aoi17-*.png` (ignored).
- Lưu ý kiểm thử #17: lượt đầu chạy pytest và UI cùng DB gây 401 vì fixture pytest dọn dữ liệu; đã khởi tạo lại và chạy tuần tự. Toàn bộ UI trên Vite dev gặp lỗi React `Invalid hook call` ở trang Admin; chưa chốt nguyên nhân, không sửa dependency hay source Admin. Đổi sang production preview thì 57/57 pass. Không khẳng định toàn bộ Vite dev đã sạch. Không gọi AI thật, không sửa `.env`, không cài dependency lên host hoặc sửa config Playwright chính; chưa chạy image build/Compose đầy đủ ở local; CI PR #72 và `develop` sau merge đã pass (mục 2). Diff ngoài SDK sạch; SDK vẫn có dòng whitespace do generator như trước.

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
- Nhánh `feature/51-ai-voice-demo` (23/11, trong Docker như #10): `pytest tests/` 124 passed, coverage tổng 96%, `services/ai/*` 100%; `scripts/lint.sh`, `mypy app tests` sạch. Frontend: `tsc`, `biome check` trên file viết tay, `vite build` sạch.
- Đo #51 (23/11, key gói miễn phí, nội dung giả; đầy đủ ở comment trên issue #51):
  - Giọng thật tiếng Việt của người dùng (tới 42 giây): gửi câu trả lời 2,8–4,1 giây; TTS 2,5–3,8 giây; tới câu hỏi tiếp 5,2–7,1 giây. STT gần như không tăng theo độ dài.
  - Giọng máy tiếng Anh: 60 giây 3,9–5,1 giây, 113 giây 4,7–7,0 giây (chưa tính TTS).
  - Lỗi với giới hạn cũ: mất mạng 1,5 giây; máy chủ không phản hồi 61,6 giây mỗi việc. Lần 18,2 giây là do kết nối treo 15 giây rồi thử lại thành công.
  - Im lặng: 8/8 đoạn bị Gemini bịa chữ khi chưa có lớp chặn; sau khi có lớp chặn thì không gọi Gemini. Người dùng đã thử micro thật và báo ổn (23/11).
- Vbee TTS (23/11, chỉ gọi `api.vbee.vn`): mọi lần gọi realtime trả 400 "This feature is not supported in user package". Bảng giá Vbee: gói VIP của người dùng chỉ có Batch TTS; Realtime TTS chỉ ở VIP+ (1 luồng). Chưa thử batch, chưa có audio hay số đo.

- Nhánh `feature/53-vieneu-tts` (23/11, trong Docker như #10): `pytest tests/` 138 passed, coverage tổng 96%, `vieneu.py` và `factory.py` 100%; `ruff`, `mypy app tests` sạch. Frontend: `tsc`, `biome check` trên file viết tay, `vite build`, `typos` 1.51.1 sạch.
- Đo #53 (23/11, RTX 3050 Ti 4 GB, giọng Hải Đăng, nội dung giả; đầy đủ ở comment trên issue #53):
  - Vòng Live của người dùng với câu trả lời mẫu: 10 câu TTS đều được, 0,6–1,4 giây; STT 2,0–3,8 giây; tới câu hỏi tiếp 3,7–6,2 giây. Người dùng báo ổn.
  - 5 câu cùng lúc 1,2–1,7 giây; 12 câu cùng lúc đều được, 1,2–2,7 giây. Khởi động khoảng 85 giây; GPU đang dùng tổng khoảng 1,7 GB.
  - VieNeu tắt: hiện chữ sau khoảng 8,3 giây (hai lần thử, tra tên máy chủ chậm); đang tải model: khoảng 0,5 giây.
  - GPU Intel bận khi mở trang Live là do Chrome vẽ màn hình; VieNeu chỉ dùng GPU NVIDIA.
  - Lượt chạy của agent gặp Gemini 429 một lần ở bước hỏi thêm; buổi phỏng vấn vẫn xong nhờ phương án dự phòng.

- Nhánh `feature/55-vieneu-main-tts` (23/11, trong Docker như #10): `pytest tests/` 140 passed, coverage tổng 96%, `services/ai/*` 100%; `scripts/lint.sh`, `mypy app tests`, `typos` 1.51.1 sạch. Không sửa frontend.
- Chạy thật qua Compose (23/11, project tạm `aoi55`, đã xóa DB và backend tạm; backend dùng image uv thay cho image build, key Gemini giả): backend nhận đủ ba biến TTS và gọi được VieNeu; danh sách gói sai thì VieNeu không khởi động, CRLF thì vẫn nhận. Khởi động 81 giây; một câu 0,3–1,3 giây (10/10); 5 câu cùng lúc 1,2–1,6 giây; 12 câu 1,3–2,6 giây (12/12); VieNeu tắt 3,8–4,0 giây, gọi một lần.
- Vòng Live của người dùng sau khi VieNeu là mặc định (23/11, log backend demo): 11 lượt có chữ, **đều dùng câu trả lời mẫu** (số token âm thanh khớp độ dài câu mẫu); VieNeu không lỗi lần nào, câu hỏi 0,6–1,2 giây; STT 1,9–2,4 giây; tổng STT, câu hỏi và TTS mỗi lượt 3,5–4,8 giây.
- Nhánh `feature/11-role-permissions` (23/11), chạy trong Docker (uv image, PostgreSQL 18 tạm trên mạng riêng `aoi11`, đã xóa; `AI_PROVIDER=fake`): `pytest tests/` 174 passed, coverage 97%; `scripts/lint.sh`, `mypy app tests`, `ruff` sạch; `alembic check` không có thay đổi; OpenAPI giống hệt `develop` nên không sinh lại client. Bỏ thử từng lớp kiểm tra (4 cách) thì test đều fail. Frontend: `tsc`, `vite build` pass.
- Nhánh `feature/12-role-login` (23/11), chạy trong Docker như #11 (mạng `aoi12`, đã xóa): `pytest tests/` 180 passed, coverage 97%; `mypy app tests`, `ty`, `ruff` sạch; `alembic check` không có thay đổi. Frontend: `tsc`, `biome check`, `vite build` sạch; sinh lại client. Playwright chạy ở local bằng Chrome có sẵn (`channel: chrome`, vite dev và backend Docker, tắt SMTP): 39/39 pass. Bỏ thử 5 bản sửa (kiểm tra `deleted_at`, `role` trong token, giữ lỗi đăng nhập, xóa cache, guard route) thì test đều fail.
- PR #59 (#12): 13/13 check pass trước khi merge.
- Nhánh `feature/13-admin-manage-users` (30/11), chạy trong Docker như #11 (mạng `aoi13`, đã xóa): `pytest tests/` 202 passed, coverage 96%, `services/user.py`, `repositories/user.py`, `routes/users.py`, `core/errors.py` 100%; `ruff`, `mypy app tests`, `ty check app` sạch; `alembic check` không có thay đổi. Frontend: sinh lại client, `tsc`, `vite build` pass, `biome check` sạch trên file đã sửa (file khác chỉ báo CRLF). Playwright ở local với Chrome có sẵn (config tạm `channel: chrome`, không commit), vite dev, backend Docker: 43/43 pass khi chạy 1 worker; khi chạy 8 worker, test chập chờn cũ "Selected mode is preserved across sessions" lỗi 1 lần, chạy riêng 3 lần đều pass.

- Issue #14: pytest backend 204 pass trên PostgreSQL tạm; sau sửa type, hai test mới pass lại. Ruff, mypy, ty, frontend build và Biome trên file frontend sửa pass. SDK được sinh lại và CI PR #64 pass; Playwright hiện có chưa bao phủ riêng luồng #14.

- #15 (30/11, Docker uv image với đúng workspace `uv.lock`, PostgreSQL 18 riêng, `AI_PROVIDER=fake`): `coverage run -m pytest tests/ -q` **249 passed** (45 test mới). Coverage bốn module Candidate 99%: router/schema/service 100%, repository 98%. Test gồm ma trận quyền, validation, audit/ẩn trường riêng, xóa mềm/tái dùng email, tìm/lọc/phân trang, các tổ hợp trạng thái phiên, trùng khi tạo/sửa/chuyển vị trí, hai request tạo đồng thời và tạo khi vị trí đang đóng/xóa ở transaction khác. `mypy app tests`, `ty check app`, `ruff check app tests`, `scripts/lint.sh` sạch; `alembic check` không có thay đổi. Có hai deprecation warning từ Starlette/httpx và google-genai, không có test fail.
- #15 frontend: sinh lại SDK; `bun run build` (TypeScript + Vite) pass; Biome trên năm file viết tay sửa/thêm sạch. Playwright bằng Chrome có sẵn, 1 worker, API/DB giả riêng: **46/46 pass**, gồm ba test mới cho Candidates (HR CRUD/tìm/lọc, lỗi trùng và hồ sơ khác vị trí, Admin chỉ đọc). Config Chrome/cổng tạm và script chụp ảnh đã gỡ; không sửa config Playwright chính. Đã xem ảnh 1440px và 390px, chiều rộng document mobile bằng viewport, không có page error. `git diff --check` sạch ngoài SDK (generator có sẵn sinh khoảng trắng cuối dòng, SDK vốn được loại khỏi hook trailing-whitespace).

- #16 (30/11, Docker uv image/cache có sẵn, `uv sync --frozen --all-packages`, PostgreSQL 18 riêng, `AI_PROVIDER=fake`): `coverage run -m pytest tests/ -q` **295 passed** (46 test mới). Bốn module câu hỏi (router/schema/service/repository) coverage **100%**. Test gồm lifecycle/audit, quyền Admin/HR và dữ liệu giữa HR, validation/không sửa source, vị trí đóng/đã xóa, từng bộ lọc và tổ hợp đầy đủ/phân trang, xóa mềm, ma trận trạng thái phiên và liên kết đã xóa, sửa/xóa câu không đổi transcript cũ. `mypy app tests`, `ty check app`, `ruff check app tests`, `ruff format app tests --check` sạch; `alembic check` không có thay đổi. Hai deprecation warning từ Starlette/httpx và google-genai như #15, không có test fail.
- #16 frontend: SDK sinh lại; `bun run build`, `tsc --noEmit` và Biome trên bốn file viết tay sạch. Toàn bộ Playwright bằng Chrome có sẵn, 1 worker, API/DB riêng: **50/50 pass**. Sau đó sửa wrapping chuỗi dài và thêm test mobile; chạy lại file `questions.spec.ts` cùng setup: **6/6 pass** (năm test nghiệp vụ: HR lifecycle/lọc/archive/xóa, lỗi đang dùng và thử lại, Admin chỉ đọc, phân trang, dialog mobile với chuỗi dài). Lỗi 409 trong test UI được giả lập vì chưa có API tạo phiên #18; backend dùng liên kết phiên thật để kiểm tra. Đã xem ảnh 1440px/390px, document không tràn ngang; dialog dài sau sửa có `scrollWidth = clientWidth` (510px desktop, 356px mobile), không có page error. Config Chrome/cổng và script chụp ảnh là tạm, không đưa vào Git. `git diff --check` ngoài SDK sạch; generator SDK vẫn có khoảng trắng cuối dòng như trước.

### 4.4 Chưa xác minh hoặc chưa làm

- uv chưa có trên máy; chưa cài dependency Python.
- Phạm vi MVP đã chốt trong repo tài liệu (xem mục 4.6): DB v0.2, kiến trúc v2 (REST, không WebSocket, Gemini cho STT/LLM, VieNeu-TTS cho TTS từ #55, BackgroundTasks, không lưu audio), MoSCoW cho UC, API spec v0.1. Các điểm cũ (Vbee, ViStreamASR, candidate xem báo cáo AI) không còn áp dụng.
- Đã có model DB v0.2 (#8), AI services (#10), phân quyền (#11), vị trí (#14), hồ sơ (#15), ngân hàng câu hỏi (#16), đề xuất/duyệt AI (#17), cấu hình phiên (#18) và mở phiên/link/hết hạn (#19). Đã có danh sách phiên (#20) và Candidate vào phiên bằng token (#22). Chưa có sửa/hủy phiên (#33), bắt đầu phiên/kiểm tra thiết bị và phỏng vấn thật (#24, #25) và đánh giá nền. #17–#19 chưa thử image build/Compose đầy đủ ở local; các check này trên CI PR đã pass. Vòng quét hết hạn #19 chưa chạy thật trong app (test gọi trực tiếp `expire_sessions`).
- #12, #13 chưa thử với image build ở local; CI trên PR và trên `develop` sau merge đã chạy Compose và Playwright (pass). Trang `/admin` chưa có ô lọc, tìm kiếm hay phân trang theo API (bảng lấy tối đa 200 tài khoản); API đã hỗ trợ. `require_role(hr)` đã được sử dụng ở API vị trí tuyển dụng #14.
- Chưa đo: TTS thành công với giới hạn mới (hết hạn mức 429), thời gian chấm điểm và đề xuất câu hỏi với giới hạn hiện tại, giọng Việt thật dài 1–2 phút.
- Gói miễn phí TTS Gemini: 3 lần/phút, 10 lần/ngày mỗi model, không đủ cho một buổi phỏng vấn. Một lần TTS lỗi 429 tốn 2 yêu cầu (1 lần gọi và 1 lần thử lại).
- #55: **vòng Live bằng mic thật với VieNeu chưa kiểm chứng.** Người dùng báo "thử và đã oke" (23/11), nhưng trong log chỉ một lượt không dùng câu mẫu (86.444 byte, khoảng 2,7 giây) và lớp chặn im lặng bỏ qua lượt đó. Không biết lúc đó có nói hay không; nếu có thì là lỗi của `may_contain_speech`. Nên thử lại trước khi làm #23, #25.
- #55 chưa thử: cài lại môi trường VieNeu trên máy khác, Traefik khi backend ở hai mạng (chưa có image), `docker compose up` đầy đủ với image backend build, máy chủ có GPU khác; chưa đánh giá riêng cách đọc từ tiếng Anh.
- STT tiếng Việt thật còn nghe sai thuật ngữ. Hỏi thêm chạy đủ 2 lần ở mọi câu gốc, kể cả khi trả lời "chưa biết".

- Chưa test thủ công #14 vì database Docker local `app` vẫn là schema template: bảng `user`, `item`, migration `fe56fa70289e`; backend AOI báo 500 khi đăng nhập do không có bảng `users`. PostgreSQL kết nối thành công sau khi người dùng đồng bộ mật khẩu. Health check `SELECT 1` không xác minh schema. Đã đề xuất tạo database/volume AOI riêng, giữ dữ liệu cũ; chưa thực hiện.

### 4.5 Bước tiếp theo (Backend)

- #20, #22 đã hoàn tất qua PR #75, #76, đã merge, hai issue đã đóng. Chưa chốt issue mới. Ứng viên tiếp theo: #24 bắt đầu phiên (kiểm tra lại điều kiện như lúc mở, đóng phiên `in_progress` quá `ends_at` + ân hạn mà #22 hiện chỉ báo `completed`), #33 sửa/hủy phiên.
- Logic hết hạn phiên `open` hiện ở ba chỗ: `_get` của service (#19), `expire_due` (#20), `expire_if_overdue` của `candidate_access` (#22), cộng vòng quét trong `main.py`. Nên gộp vào một repository/service ở issue sau (chưa tạo issue). Giữ quy ước khóa ở mục 4.1; regenerate AI thuộc #32. Không tự bắt đầu tính năng, merge hoặc xóa nhánh.
- Có thể gộp vào issue sau (chưa tạo issue): chuyển vòng quét hết hạn sang service/repository; ghi `updated_at` khi cấp lại gặp hết hạn; tách thông báo "chưa có tiêu chí" khỏi "tổng khác 100".

- Chuẩn bị database local riêng theo migration DB v0.2 sau khi thống nhất với người dùng, rồi test thủ công #14 (HR tạo/sửa/xóa, Admin chỉ đọc). Không xóa volume cũ. Code tiếp theo theo API spec và DB v0.2; M1 còn #30.
- Lưu ý cho #30: viết lại `DELETE /users/{id}` theo spec (409 `CANNOT_MODIFY_SELF`, lỗi có `code`, 404 cho tài khoản đã vô hiệu hóa), thêm `POST /users/{id}/restore` (409 `EMAIL_TAKEN` nếu email đã bị tài khoản khác dùng); trang `/admin` cần bật `include_deleted` để thấy và khôi phục tài khoản.
- Máy chủ thật chưa biết có GPU NVIDIA không (#55 để ngoài phạm vi). Không có GPU thì ứng viên chỉ thấy chữ, trừ khi đặt `AI_TTS_PROVIDER=gemini` (gói trả phí).
- Sơ đồ còn ghi Gemini cho TTS, chưa sửa: `aoi-spec-v2/AOI-system-architecture-mvp-v2.drawio` (ô "Gemini"), `docs/AOI-system-architecture-mvp.drawio` (ô "Gemini API").
- Đề xuất issue, chưa tạo: gửi kèm câu hỏi làm ngữ cảnh cho STT; giảm hỏi thêm khi ứng viên nói không biết; tạo sẵn TTS cho câu hỏi ngân hàng; phát âm thanh dần trong trình duyệt; giảm vẽ lại liên tục của `VoiceOrb` khi đang chờ.
- Trước khi dùng với ứng viên thật: chuyển key sang gói trả phí (quyền riêng tư, hạn mức).
- Mỗi issue một nhánh `feature/<số>-<tên>` từ `develop`, xin duyệt trước khi tạo nhánh và code.

### 4.6 Tài liệu phạm vi MVP (repo tài liệu, cập nhật 16/11)

Từ 16/11 bộ tài liệu MVP nằm trong `docs/aoi-spec-v2/` của repo tài liệu (thư mục đổi tên thành `aoi docs/`, thấy ngày 30/11) (repo Git local, chưa commit, không có remote). Các file cũ hơn vẫn ở `docs/`.

- **Mới `AOI-api-spec-v0.1.md` (16/11):** đặc tả API MVP: quy ước (JWT cho Admin/HR, header `X-Session-Token` cho candidate, lỗi theo `code`), ma trận quyền (Admin quản lý tài khoản và chỉ đọc nghiệp vụ, HR toàn quyền nghiệp vụ), endpoint gắn MoSCoW và số issue, luồng candidate theo lượt, kết thúc phiên (kiểm tra trễ + vòng lặp `asyncio` 60 giây), đánh giá nền, mã lỗi. Không cần thêm bảng/cột ngoài DB v0.2.
- **Quyết định người dùng chốt 16/11 khi viết spec:** DB v0.2 là nguồn đúng khi mâu thuẫn; bỏ endpoint candidate tự kết thúc sớm; bỏ đăng ký công khai và quên mật khẩu; phiên không có câu trả lời thì không tạo `evaluations`; 12 quy tắc ở mục 7 của spec (vị trí `closed` chặn thêm ứng viên/phiên, chặn xóa khi đang dùng, `question_count` ≤ số câu đã chọn, chỉ kết luận phiên `completed`, ân hạn 30 giây sau `ends_at` cho lượt đang mở, khởi động lại thì đánh giá `processing` chuyển `failed`...).
- **`business-rules-and-flows.md`:** chuyển từ `docs/` vào `aoi-spec-v2/`; thêm ghi chú đầu file rằng đây là nghiệp vụ đầy đủ, phạm vi MVP xem MoSCoW mục 5 và API spec mục 7. Thân bài giữ nguyên. Đã sửa link tương đối trong file và trong `docs/use-case-diagrams-agent-prompt.md`.

- **Mới `AOI-use-case-moscow.md`:** MoSCoW cho UC-01..38, căn cứ DB v0.2 và kiến trúc v2. Kết quả: 18 Must, 12 Should, 3 Could, 1 Won't (UC-24 lịch sử kết luận); UC-01, 03, 38 gộp vào UC khác, UC-37 là yêu cầu chung. Mục 5 liệt kê 14 quy tắc trong `business-rules-and-flows.md` bị cắt khỏi MVP (lần ứng tuyển, lý do hủy, lý do kết thúc, sự cố phiên, "Không đủ dữ liệu", lịch sử kết luận...).
- **`uc-description.md`:** thêm cột MoSCoW; viết lại mô tả 28 UC cho khớp MVP (tên UC và cột Quan hệ giữ nguyên). Sơ đồ `AOI-use-cases.drawio` chưa cập nhật theo.
- **23/11 (#55):** `AOI-architecture-mvp-v2-details.md` (AI services, mục 6, bước lượt, triển khai ba container) và `AOI-api-spec-v0.1.md` (dòng lỗi 502) đã ghi VieNeu-TTS; chưa commit vì repo tài liệu chỉ để local.
- **`AOI-architecture-mvp-v2-details.md`:** viết lại theo nhãn sơ đồ v2 và DB v0.2: `interview_turns` là checkpoint, trạng thái đánh giá trong `evaluations`, bỏ trạng thái "tạm dừng phiên", CV lưu trên volume của container backend.
- **`AOI-system-architecture-mvp-v2.drawio`:** thêm mũi tên Business APIs → AI services (cho UC-09). Đã kiểm tra XML hợp lệ, chưa mở bằng draw.io.
- Quy tắc thời gian: theo DB v0.2, đã bắt đầu trong khung giờ thì được làm đủ thời lượng (khác `business-rules-and-flows.md` mục 9).
- Đã chốt: LLM lỗi khi phỏng vấn thì bỏ câu hỏi thêm, dùng nguyên văn câu gốc (issue #24); khởi động lại thì đánh giá `processing` chuyển `failed` (API spec mục 7). Còn là đề xuất ghi trong tài liệu, chưa được người dùng xác nhận riêng: CV lưu trên volume backend; UC-09 xếp Should thay vì Must.
- `AOI-system-architecture-mvp-v2.drawio` có hai bản khác nhau: `docs/` (sửa 10:04) và `docs/aoi-spec-v2/` (09:36). Chưa chọn bản chính.
- 16/11: đã xóa bản copy `aoi-platform/docs/` (vào Thùng rác, không có file nào chỉ có ở đó); `project-context.md` mục 1, 4, 5 và `AGENTS.md` đã trỏ sang `aoi-spec-v2/` (trong nhánh `feature/7-backend-layering`).

## 5. Môi trường máy hiện tại

- Kết thúc #22 (09/12, phiên Claude): đã xóa môi trường test `aoi22` và demo VieNeu (`aoi-demo-api`, `aoi-demo-db` cùng volume, `aoi-vieneu-vieneu-1`, mạng `aoi-vieneu_vieneu`, volume `aoi-demo-venv`). Volume `aoi10-venv` bị hỏng (alembic báo "required file not found"), chưa xóa; khi cần venv thì tạo volume mới hoặc dùng `UV_PROJECT_ENVIRONMENT=/tmp/venv`. Giữ `aoi10-uvcache`, `aoi-platform_app-db-data`. Docker Desktop đang bật. Không gọi AI thật ngoài demo Live, không sửa `.env`.

- Kết thúc #19 (30/11, phiên Claude): đã xóa container `aoi19fix-db`, mạng `aoi19fix` và volume tạm (`docker rm -v`); lỡ tải `alpine:latest` khi kiểm tra venv, đã xóa. Giữ `aoi10-venv`/`aoi10-uvcache`. Không cài dependency lên host, không gọi AI thật, không sửa `.env`. Worktree Codex của #19 (`C:/Users/nghmi/.codex/worktrees/8c87/aoi-platform`, ổ C) còn đó, có các file client sinh tự động bị sửa chưa commit (có vẻ do CRLF); chưa dọn.

- Kết thúc #18 (30/11): đã dừng Vite 5188, dọn các container/mạng/volume thử `aoi18`, snapshot `aoi18-combined`, rồi Compose `aoi18` dùng để giải conflict. Junction dependency, compose/config/helper tạm đều đã gỡ; không cài dependency lên host, không gọi AI thật hay sửa `.env`. Kiểm tra khi cập nhật handoff: `docker ps` rỗng, không còn volume `aoi17`/`aoi18`, giữ `aoi10-venv`/`aoi10-uvcache` và DB cũ. Worktree #18 ở `../aoi-worktrees/issue-18` hiện vẫn còn và sạch; chưa dọn worktree sau merge trong lần cập nhật tài liệu này. Giữ nhánh tính năng.

- Kết thúc #17 (30/11): đã dừng preview/Vite cổng 5177, xóa `aoi17-api`, `aoi17-tools`, `aoi17-db`, mạng `aoi17` và volume PostgreSQL tạm; giữ cache `aoi10-venv`/`aoi10-uvcache`. Môi trường `aoi18-tools`/`aoi18-db` đã có khi bắt đầu #17, không đụng tới. Dependency cache #17 đã đồng bộ lại theo lockfile workspace. Các helper/config test #17 chỉ là file tạm, không đưa vào Git.

- Kết thúc #16 (30/11): đã dừng Vite cổng 5176, xóa container `aoi16-api`, `aoi16-tools`, `aoi16-db`, mạng `aoi16` và volume PostgreSQL tạm qua `docker rm -v`. `docker ps` rỗng; giữ cache `aoi10-venv`/`aoi10-uvcache` và toàn bộ DB/container cũ. Không cài dependency lên host, không gọi AI thật, không sửa `.env` hay config Playwright chính.

- Kết thúc #15 (30/11): đã dừng Vite cổng 5175 và xóa container `aoi15-api`, `aoi15-tools`, `aoi15-db`, mạng `aoi15` cùng volume PostgreSQL tạm. `docker ps` lúc dọn xong rỗng. Không thao tác trên container/volume DB cũ của dự án; giữ cache `aoi10-venv`, `aoi10-uvcache`. Không cài dependency hay tải model lên máy host. Ảnh kiểm tra nằm trong `frontend/test-results/` (ignored).

- Bun có trong PATH (`~/.bun/bin`), `frontend/node_modules` đã có. uv chưa có. Chưa cài Zizmor.
- Đã dọn 23/11: container và mạng demo của #53, #55, dev server cổng 5173, junction `frontend/node_modules` và `.claude/launch.json` trong worktree `handoff-issue-10-fcb317`. Không có container nào của dự án đang chạy. Bật lại VieNeu theo `backend/README.md`.
- File VieNeu ở `D:/App/VieNeu` (`gpu-venv` 7,4 GB, `cpu-venv` 0,9 GB, `hf` 1,1 GB, script đo `test.py`, `e2e.py`). Đĩa Docker đã chuyển sang `D:\App\Docker` (23/11). **Không tải thêm gì vào ổ C** (người dùng yêu cầu 23/11); dùng `D:/App`.
- Docker Desktop được bật 22/11 để chạy kiểm tra #10. Còn hai volume cache `aoi10-venv`, `aoi10-uvcache` (venv và cache của uv, #11–#13 dùng lại), xóa được bất cứ lúc nào; container và mạng tạm đã xóa (lần gần nhất: `aoi13` ngày 30/11, cùng junction `node_modules` tạm trong worktree #13). Image `ghcr.io/astral-sh/uv:python3.14-bookworm` và `postgres:18` vẫn còn.
- `.env` của checkout chính có `AI_PROVIDER=gemini` và `GEMINI_API_KEY` (gói miễn phí, người dùng tự thêm 22/11), cùng `VBEE_APP_ID`, `VBEE_TOKEN` (23/11, chỉ để thử; token không ghi ngày hết hạn, người dùng nên xóa app trên Vbee nếu không dùng). Agent không in hay chép giá trị. Chạy pytest local với file này thì test `test_tests_run_with_the_fake_provider` sẽ fail; khi test local đặt `AI_PROVIDER=fake`. CI không bị ảnh hưởng vì dùng `.env.example`.
- `.env`, `frontend/.env` local bị ignore, không nằm trong commit nào. `.env` trong commit đầu tiên chỉ có giá trị mặc định của template.
- Đã xóa `project/.claude/` (chỉ chứa `launch.json` do phiên frontend tạo, nằm ngoài repo).
- Repo tài liệu (nay là thư mục `aoi docs/`, trước là `AOI - AI Online Interview Platform/`) cố ý chỉ để local; đã bỏ ignore `docs/` trong repo đó, chưa commit.
- Dev server frontend cổng 5173: 16/11 đã dừng bản chạy từ checkout chính và chạy lại từ worktree `.claude/worktrees/handoff-issue-9-3ddb15` (code #9), chạy nền theo phiên Claude, tắt khi phiên kết thúc.
- Worktree của Claude không có `node_modules`; khi kiểm tra frontend trong worktree đã dùng `node_modules` của checkout chính (`aoi-platform/node_modules`), không cài thêm.

## 6. Dependency (kiểm tra 09/11, chưa làm lại)

- PR Dependabot: #3 frontend (TypeScript 6 → 7, @hookform/resolvers 6 → 7, major), #2 GitHub Actions, #1 Docker Playwright 1.64.1 → 1.65.0, sau đó thêm #4 GitHub Actions. Đều target `main`. Kiểm tra 22/11: cả 4 PR ở trạng thái CLOSED, không merge; chưa rõ ai đóng, cũng chưa có PR Dependabot mới nhắm vào `develop`.
- Dependabot Alerts API trả 403 (alerts đang tắt); không kết luận được là không có lỗ hổng.
- Đề xuất (chưa duyệt): chạy ổn baseline trước, review từng PR, không merge nhóm major khi chưa kiểm tra tương thích.
- Chưa chạy deploy; deploy chỉ có trigger thủ công, chưa cấu hình runner/secrets.

## 7. Bước tiếp theo chung

- Promote `develop` → `staging` → `main` bằng PR (người dùng chốt 30/11). Chưa promote lần nào.
- Đề xuất, chưa chốt: lần promote đầu khi xong M1 (còn #30); merge PR promote bằng merge commit, không squash. Cần một môi trường chạy bản `staging` (chưa có; lúc đầu có thể dùng Docker Compose trên máy dev).
- Mọi thay đổi tuân thủ `control/AGENTS.md` và `control/rules/git.md`.

## 8. Prompt khi đổi account hoặc công cụ khác

> Đọc control/AGENTS.md và các file context/handoff trong control/entries/. Kiểm tra source và Git hiện tại, tóm tắt trạng thái và bước tiếp theo cho tôi. Không tạo, sửa, xóa file, cài đặt, khởi động dịch vụ, thay đổi Git hoặc triển khai khi chưa hỏi và được tôi đồng ý.
