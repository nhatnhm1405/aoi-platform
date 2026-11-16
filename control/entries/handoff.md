# AOI — Handoff

Cập nhật: 15/11/2026 (Asia/Saigon). Các mục có nhãn "09/11" là kết quả task cũ, giữ nguyên.
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài.

## 0. Trạng thái Git ngày 15/11

- Người dùng duyệt chia thay đổi thành 3 commit trên `main`, sau `a3f9dc0` ("Initial commit"), và đã push lên `origin/main` (`a3f9dc0..bd4940c`). Ba commit này đi thẳng vào `main` trước khi có mô hình nhánh.
  1. `chore: use env examples and main branch in CI`: bỏ tracking 2 `.env`, thêm 2 `.env.example`, 7 workflow, `.gitignore`, `deployment.md`, `development.md`.
  2. `feat(frontend): add candidate interview prototype`: phần prototype ở mục 0.1.
  3. `docs: add AOI control kit and CLAUDE.md`: `control/` (gồm file này) và `CLAUDE.md` ở root.
- `.env` trong commit ban đầu (đã có trên GitHub) chỉ chứa giá trị mặc định của template. `.env` local khác bản đó, bị ignore và không nằm trong commit nào.
- Kiểm tra trước khi commit: quét mẫu bí mật trong file mới → không thấy; `.env.example` chỉ có placeholder.
- Phiên frontend riêng đã làm prototype không cập nhật handoff; mục 0.1 viết từ việc đọc code.
- Sau đó người dùng chốt mô hình nhánh (xem `control/rules/git.md`). `develop` và `staging` tạo từ `main` tại `bd4940c`, đã push.
- Nhánh `feature/branching-setup` (từ `develop`) gồm 5 commit: CI chạy thêm trên `staging`/`develop`; pin hash action, giới hạn quyền và tắt persist-credentials trong `control/.github/workflows/validate-control.yml` để Zizmor hết báo lỗi; ghi mô hình nhánh vào `rules/git.md` và project context; thêm `biome-ignore` cho 3 `!important`; cập nhật handoff này. Merge về `develop` và push cần người dùng duyệt.

### 0.1 Prototype frontend (mới, không có trong handoff 09/11)

- Mục đích: mock giao diện luồng Candidate vào phỏng vấn; chỉ dữ liệu giả, không gọi backend. Nội dung này suy ra từ code, không có tài liệu nào xác nhận mục đích hoặc người duyệt task.
- File mới (cùng ngày sửa 15/11): `frontend/src/routes/prototype.tsx` (layout), `frontend/src/routes/prototype/{index,join.$token,confirm,check,interview,complete}.tsx`, `frontend/src/components/Prototype/{mock.ts,parts.tsx,VoiceOrb.tsx}`.
- Luồng màn hình: `/prototype` chuyển sang `/prototype/join/demo`, rồi `confirm`, `check`, `interview`, `complete`. Token `demo` hợp lệ, `expired` là hết hạn, token khác là không hợp lệ.
- Layout prototype chỉ dùng giao diện sáng, gỡ class `dark` khi mount, nạp font Inter từ Google Fonts, và hiện thanh chuyển màn hình 1–5 chỉ khi dev.
- `index.css` thêm token màu qua selector `:root:has(.aoi-proto)` và keyframes; `routeTree.gen.ts` được sinh lại để có các route này.
- Đã kiểm tra 15/11 (chỉ đọc): `bunx tsc -p tsconfig.build.json --noEmit` → pass. `bunx biome check` (không `--write`) trên các file prototype và `index.css` → 3 cảnh báo `noImportantStyles` ở khối reduced-motion của `index.css`.
- Script `lint` của frontend chạy `biome check --write --unsafe`, sẽ tự xóa các `!important` này. Đã thêm `biome-ignore` có lý do trên `feature/branching-setup`; `bunx biome check` trên các file prototype và `index.css` → sạch.
- `bunx biome check ./` toàn frontend trên máy Windows báo 66 lỗi, tất cả là format do CRLF (`core.autocrlf=true`); blob trong Git là LF nên không ảnh hưởng CI Linux. Chưa xác nhận bằng CI thật.
- Chưa xác minh: `vite build`, chạy trên trình duyệt, tương thích Playwright.

## 1. Task được người dùng duyệt (09/11)

1. Đổi nhánh chính từ master sang main, đồng bộ local/GitHub và các tham chiếu workflow liên quan.
2. Chuyển deploy.yml sang chạy thủ công.
3. Đánh giá có cần cập nhật dependency; chưa được yêu cầu nâng phiên bản hoặc merge PR.

## 2. Kết quả và kiểm chứng

- Đã đổi master -> main trên GitHub; default branch hiện là main. Commit remote trước/sau đổi tên giống nhau.
- Nhánh local là main, upstream là origin/main, origin/HEAD trỏ origin/main; đã fetch/prune remote-tracking refs cũ.
- 3 PR đang mở được xác nhận target main; không merge hoặc sửa dependency.
- Python/PyYAML: deploy chỉ có workflow_dispatch; năm branch filter dùng main; không còn master trong workflow YAML; hướng dẫn deploy khớp.
- git diff --check -> pass. HEAD local, staged changes, README, hai .env local, các package manifest/lockfile và Docker image version được giữ nguyên trong bước chỉnh local.
- Đổi tên nhánh là thay đổi duy nhất đã thực hiện trên GitHub. Các file deploy/CI/context sửa local chưa commit hoặc push; cần xuất bản chúng trong bước được người dùng duyệt sau.

- `.github/workflows/deploy.yml` chỉ còn `workflow_dispatch`; bỏ trigger push và paths-ignore của trigger đó. Giữ nguyên các bước deploy; chưa chạy workflow.
- Cập nhật branch filter sang `main` cho `playwright.yml`, `guard-dependencies.yml`, `test-backend.yml`, `test-docker-compose.yml`, `zizmor.yml`.
- Cập nhật phần hướng dẫn tương ứng trong `deployment.md`.
- Giữ nguyên mọi thay đổi chưa commit từ các task trước; không commit/push nội dung source/config, không merge PR, không triển khai.

## 3. Dependency đã kiểm tra

- Repo: `nhatnhm1405/aoi-platform`.
- PR #3: nhóm frontend có TypeScript 6.0.3 -> 7.0.2 và @hookform/resolvers 6.0.1 -> 7.0.1 (major), cùng một số minor/patch.
- PR #2: nhóm GitHub Actions; PR #1: Docker Playwright 1.64.1 -> 1.65.0.
- PR #3 tại thời điểm xem: test-backend, test-docker-compose, pre-commit đạt; job Playwright changes thất bại, các shard test chưa chạy. Đây là checks của PR trên GitHub, không xác nhận source local chưa commit đã chạy được.
- Dependabot Alerts API trả 403 và thông báo tính năng alerts đang tắt; CLI còn báo thiếu scope. Không thể dùng kết quả này để kết luận dependency không có lỗ hổng. Chưa bật alerts hay đổi quyền xác thực.
- Chưa đổi package manifest, lockfile, Docker image version hoặc action version.
- Đề xuất: chạy ổn baseline trước; xử lý security fix đã xác minh khi có, review minor/patch riêng, không merge cả nhóm major mà chưa kiểm tra tương thích. Đây là đề xuất, không phải task cập nhật đã được duyệt.

## 4. Trạng thái được giữ từ các task trước

- `control/` và `docs/` đã được copy vào project chính. `docs/` bị ignore nên checkout khác có thể thiếu tài liệu.
- Hai file local `.env`, `frontend/.env` giữ nguyên, bị ignore và đã bỏ tracking. Staged deletion là thay đổi Git index, không xóa file trên máy.
- `.env.example`, `frontend/.env.example` dùng public placeholder. `development.md` và bốn workflow kiểm thử đã được cập nhật bước chuẩn bị environment.
- Backend, README và dependency vẫn là template; chưa có nghiệp vụ AOI phía backend. Frontend có thêm prototype giao diện dùng dữ liệu giả (mục 0.1).

## 5. Những việc chưa xác minh hoặc chưa được phép thực hiện

- Chưa chạy app, database, migration, test local hoặc CI cho các thay đổi local chưa commit.
- Máy trước đó chưa tìm thấy uv/Bun trong PATH, chưa có `.venv` hoặc `frontend/node_modules`.
- Trigger deploy thủ công không phải cấu hình hạ tầng deploy đã hoàn thành; Docker Compose workflow vẫn cần self-hosted runner và secrets phù hợp.
- Các khác biệt tài liệu STT/TTS, quyền candidate và phạm vi MVP vẫn cần làm rõ; xem project context.
- Chưa được duyệt commit/push nội dung đang thay đổi, chạy deploy hoặc cập nhật dependency.

## 6. Bước tiếp theo

- Kiểm tra branch, upstream và Git status hiện tại; giữ staged deletion của hai .env và mọi thay đổi của người dùng.
- Xin duyệt merge `feature/branching-setup` vào `develop` và push.
- Xem kết quả CI của lần push lên `main` (`bd4940c`), nhất là workflow pre-commit.
- Hỏi người dùng thứ tự promote dùng PR hay merge trực tiếp.
- Hỏi người dùng mục đích prototype và có thuộc phạm vi MVP không.
- Bun đã có trong PATH (`~/.bun/bin`), `frontend/node_modules` đã có; uv vẫn chưa có.
- Chốt bước kiểm tra/chạy template và các lệnh cần cài trước khi thực hiện.
- Review diff và xin duyệt trước khi commit/push source/config. Việc đổi nhánh trên GitHub không tự xuất bản các file local đã sửa.
- Nếu tiếp tục dependency: xem từng PR và checks/log thực tế, xác định security/compatibility; xin phép trước mọi cập nhật/merge.
- Mọi thay đổi vẫn tuân thủ `control/AGENTS.md`.

## 7. Prompt khi đổi account

> Đọc control/AGENTS.md và các file context/handoff trong control/entries/. Kiểm tra source hiện tại, tóm tắt trạng thái và bước tiếp theo cho tôi. Không tạo, sửa, xóa file, cài đặt, khởi động dịch vụ, thay đổi Git hoặc triển khai khi chưa hỏi và được tôi đồng ý.
