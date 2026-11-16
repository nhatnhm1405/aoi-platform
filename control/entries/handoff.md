# AOI — Handoff

Cập nhật: 16/11/2026 (Asia/Saigon).
Đọc [project-context.md](./project-context.md) để nắm thông tin lâu dài. File này chỉ giữ trạng thái mới nhất và bước tiếp theo, không phải lịch sử chat.

## 1. Trạng thái nhánh (kiểm tra 16/11)

| Nhánh | Commit | Ghi chú |
|---|---|---|
| `main` | `bd4940c` | Production. 3 commit 15/11 đi thẳng vào đây, trước khi có mô hình nhánh. |
| `staging` | `bd4940c` | Tạo từ `main`, chưa promote gì. |
| `develop` | `7e2a5fc` | Đã merge `feature/branching-setup` và `feature/ignore-launch-json` (merge `--no-ff`). Đã push. |
| `feature/branching-setup`, `feature/ignore-launch-json` | | Đã merge, chỉ có ở local. **Không xóa nhánh nào** (người dùng chốt 16/11). |

- Mô hình nhánh và quy tắc: `control/rules/git.md`. Không commit trực tiếp lên `main`/`staging`/`develop`; mọi việc làm trên `feature/*` hoặc `hotfix/*`, mỗi lần tạo nhánh, merge, push đều xin duyệt.
- Lịch sử 15/11 trên `main`: bỏ tracking 2 `.env` và thêm `.env.example` (placeholder); CI dùng `main`, deploy chỉ chạy thủ công; prototype frontend; control kit và `CLAUDE.md`.
- Trên `develop` thêm: CI chạy trên cả `staging`/`develop`; mô hình nhánh trong `rules/git.md` và project context; `biome-ignore` cho 3 `!important` reduced-motion trong `index.css`; pin hash action, giới hạn quyền, tắt persist-credentials trong `control/.github/workflows/validate-control.yml`; ignore `.claude/launch.json`.

## 2. CI thực tế trên GitHub

- `main` (`bd4940c`): Test Backend, Test Docker Compose pass; Zizmor và pre-commit fail do `validate-control.yml` (đã sửa trên `develop`); Playwright fail.
- `develop` (`7e2a5fc`): Test Backend, Test Docker Compose, **Zizmor pass**; Playwright fail.
- Lỗi Playwright: bước `dorny/paths-filter` chạy `git fetch ... origin main develop` → exit 128. Chưa điều tra nguyên nhân, chưa sửa. Không liên quan code prototype.
- Chưa có lần chạy pre-commit trên `develop` để xác nhận đã xanh (workflow này chạy theo pull request).

## 3. Prototype frontend

- Mock giao diện luồng Candidate vào phỏng vấn, dữ liệu giả, không gọi backend. Mục đích suy ra từ code; phiên làm prototype không để lại handoff.
- File: `frontend/src/routes/prototype.tsx`, `frontend/src/routes/prototype/{index,join.$token,confirm,check,interview,complete}.tsx`, `frontend/src/components/Prototype/{mock.ts,parts.tsx,VoiceOrb.tsx}`; token màu và keyframes trong `index.css`.
- Luồng: `/prototype` → `/prototype/join/demo` → `confirm` → `check` → `interview` → `complete`. Token `demo` hợp lệ, `expired` hết hạn, khác là không hợp lệ.
- Đã kiểm tra: `bunx tsc -p tsconfig.build.json --noEmit` pass; `bunx biome check` (không `--write`) trên file prototype và `index.css` sạch.
- Biome toàn frontend trên Windows báo 66 lỗi format, tất cả do CRLF (`core.autocrlf=true`); blob trong Git là LF.
- Chưa xác minh: `vite build`, chạy trên trình duyệt, test Playwright.

## 4. Môi trường máy hiện tại

- Bun có trong PATH (`~/.bun/bin`), `frontend/node_modules` đã có. uv chưa có. Chưa cài Zizmor.
- `.env`, `frontend/.env` local bị ignore, không nằm trong commit nào. `.env` trong commit đầu tiên chỉ có giá trị mặc định của template.
- Đã xóa `project/.claude/` (chỉ chứa `launch.json` do phiên frontend tạo, nằm ngoài repo).
- Repo tài liệu `AOI - AI Online Interview Platform/` cố ý chỉ để local; đã bỏ ignore `docs/` trong repo đó, chưa commit.

## 5. Dependency (kiểm tra 09/11, chưa làm lại)

- PR Dependabot: #3 frontend (TypeScript 6 → 7, @hookform/resolvers 6 → 7, major), #2 GitHub Actions, #1 Docker Playwright 1.64.1 → 1.65.0. Đều target `main`, chưa merge. Đã có PR Dependabot mới rebase sau ngày 15/11.
- Dependabot Alerts API trả 403 (alerts đang tắt); không kết luận được là không có lỗ hổng.
- Đề xuất (chưa duyệt): chạy ổn baseline trước, review từng PR, không merge nhóm major khi chưa kiểm tra tương thích.

## 6. Chưa xác minh hoặc chưa làm

- Chưa chạy app, database, migration hay test local.
- Deploy chỉ có trigger thủ công; chưa cấu hình runner/secrets, chưa chạy.
- Khác biệt tài liệu (STT/TTS, quyền candidate, phạm vi MVP) chưa đối chiếu với bản v2/v0.2 trong repo tài liệu.

## 7. Bước tiếp theo

- Hỏi người dùng: promote `develop` → `staging` → `main` dùng PR hay merge trực tiếp.
- Điều tra lỗi Playwright `paths-filter` (exit 128), nếu được duyệt.
- Hỏi người dùng mục đích prototype và có thuộc phạm vi MVP không.
- Đọc tài liệu v2/v0.2 trong repo tài liệu khi bắt đầu task backend/DB.
- Mọi thay đổi tuân thủ `control/AGENTS.md` và `control/rules/git.md`.

## 8. Prompt khi đổi account hoặc công cụ khác

> Đọc control/AGENTS.md và các file context/handoff trong control/entries/. Kiểm tra source và Git hiện tại, tóm tắt trạng thái và bước tiếp theo cho tôi. Không tạo, sửa, xóa file, cài đặt, khởi động dịch vụ, thay đổi Git hoặc triển khai khi chưa hỏi và được tôi đồng ý.
