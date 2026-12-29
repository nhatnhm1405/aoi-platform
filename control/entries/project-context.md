# AOI — Project Context

Cập nhật: 23/12/2026 (Asia/Saigon).
Đọc cùng [handoff.md](./handoff.md) trước khi tiếp tục công việc. Đây là context của project, không phải toàn bộ lịch sử chat.

## 1. Project và thư mục làm việc

- AOI = AI Online Interview Platform, dự án internship khoảng 3 tháng (Nov–Jan).
- Mục tiêu: nền tảng phỏng vấn trực tuyến bằng AI, gồm Admin, HR và Candidate; hỗ trợ nội dung phỏng vấn, audio/transcript và đánh giá tham khảo để HR xem xét.
- Project code hiện tại: thư mục chứa `backend/`, `frontend/`, `control/` và file này — tên local là `aoi-platform`.
- Đường dẫn local hiện tại: `D:/FTI Internship (Nov-Jan)/project/aoi-platform`. Khi đổi máy, dùng root của bản checkout đang mở, không phụ thuộc đường dẫn tuyệt đối này.
- Có hai repo nằm cạnh nhau trong `D:/FTI Internship (Nov-Jan)/project/` (người dùng xác nhận ngày 15/11/2026):
  - `aoi-platform/`: repo code, có trên GitHub (`nhatnhm1405/aoi-platform`). Mọi việc coding làm ở đây.
  - `aoi docs/` (trước 30/11 tên là `AOI - AI Online Interview Platform/`; agent thấy thư mục đã đổi tên ngày 30/11): repo tài liệu và materials. Bộ tài liệu MVP mới nhất nằm trong `docs/aoi-spec-v2/` của repo này; đọc tài liệu ở đây (xem mục 5).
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
| Đăng nhập | JWT có vai trò qua `/auth/login`, `/auth/me`; không có đăng ký công khai và khôi phục mật khẩu (issue #12); backend kiểm tra vai trò Admin/HR bằng `require_role` (issue #11), frontend có menu và guard theo vai trò; Admin tạo, sửa tài khoản theo `role` (issue #13); chưa có Candidate (M3) |
| Dữ liệu | 10 bảng và 9 enum của DB v0.2 đã có model và migration đầu (issue #8); template Items đã bỏ. Chưa có API/nghiệp vụ cho các bảng AOI ngoài `users` |
| Công cụ | uv/uv.lock cho Python; Bun/bun.lock cho frontend |
| Triển khai | Docker Compose + Traefik; build frontend rồi phục vụ qua FastAPI |
| Kiểm thử | Pytest backend, Playwright frontend, các workflow CI của upstream |
| Health check | `GET /api/v1/utils/health-check/` chạy `SELECT 1`; 200 khi DB ổn, 503 khi không kết nối được (từ issue #7) |
| AI | `backend/app/services/ai/` là chỗ duy nhất gọi AI (Gemini qua SDK `google-genai`; TTS là VieNeu-TTS chạy tại chỗ, cần GPU NVIDIA; đổi về Gemini bằng `AI_TTS_PROVIDER=gemini`, issue #55): STT, TTS, đề xuất/diễn đạt câu hỏi, hỏi thêm, chấm điểm (issue #10). `AI_PROVIDER=fake` mặc định, dùng cho mọi test; `gemini` cần `GEMINI_API_KEY` trong `.env`. Mới chỉ endpoint demo `/dev/ai/*` dùng (chỉ bật ở môi trường development, issue #51) |

- Backend phân lớp Router (`api/routes/`) – Schema (`schemas/`) – Model (`models/`) – Service (`services/`) – Repository (`repositories/`), DI ở `api/deps.py`; quy ước ở `backend/README.md` (từ issue #7).
- Endpoint mới khai báo vai trò bằng `require_role(...)`; Admin không bao gồm quyền HR (API spec mục 2). Lỗi mới dùng `AppError` với `code` theo API spec mục 8 (issue #11).
- Giữ SQLModel, không chuyển sang SQLAlchemy trực tiếp (người dùng chốt 16/11/2026, issue #7).
- Tài khoản (người dùng chốt 30/11/2026, issue #13): người dùng chỉ tự đổi tên và mật khẩu, không tự đổi email, không tự xóa tài khoản (vô hiệu hóa là việc của Admin, #30). Tạo tài khoản không gửi email; Admin tự báo mật khẩu. Đã ghi bổ sung vào API spec 3.2.
- Code nghiệp vụ chỉ gọi AI qua `AIService` (`AIServiceDep`), không import SDK Gemini (issue #10, theo kiến trúc v2 mục 4).
- Model Gemini mặc định chọn qua spike #10 (22/11/2026): `gemini-3.5-flash-lite` cho STT/LLM, `gemini-3.8-flash-lite-tts` cho TTS, một giọng `Kore`. `gemini-2.5-flash` không dùng được với key mới. Model là setting, đổi được không cần sửa code; số liệu đo ở comment trên issue #10.
- Giới hạn AI theo từng việc (người dùng duyệt 23/11/2026, issue #51): STT 8 giây / thử lại 1, diễn đạt lại và hỏi thêm 5 giây / 1, TTS 8 giây / 1, chấm điểm và đề xuất câu hỏi 20 giây / 2. Gemini không nhận deadline dưới 10 giây, nên adapter gửi tối thiểu 10 và tự cắt sớm.
- Câu trả lời WAV không có tiếng nói không được gửi cho AI, vì model bịa chữ khi im lặng; `transcribe` trả chuỗi rỗng (issue #51).
- **TTS chính là VieNeu-TTS** (người dùng chốt 23/11, issue #55, thay "Gemini cho TTS" ở kiến trúc v2): mã nguồn mở, giọng Hải Đăng, chạy tại chỗ, không có hạn mức, cần GPU NVIDIA; kết quả thử ở issue #53. Lỗi hoặc tắt thì hiện chữ, không tự chuyển sang Gemini. Vbee đã thử 23/11: gói VIP của người dùng không có Realtime TTS. Đổi nhà cung cấp là quyết định của người dùng và phải ghi lại.
- **STT chính là Gemini Live qua WebSocket** (người dùng chốt 18/12/2026, issue #111; thay quyết định 09/12 "MVP giữ Gemini STT theo lượt, live transcript sau MVP"): ứng viên thấy chữ live khi đang nói, text cuối của Gemini Live là transcript chính thức (lưu `answer_text`, dùng để hỏi thêm và chấm điểm). Đề xuất trong #111: giữ `POST /answer/voice` (Gemini STT theo lượt) làm dự phòng khi Live lỗi, rồi mới tới trả lời bằng chữ. Căn cứ: đo 18/12 bằng mic thật trên trang spike #85 (1 câu 16,4 giây): Gemini Live (`gemini-3.5-transcribe-live`) đúng nguyên văn kể cả thuật ngữ IT, có text cuối 0,3 giây sau Stop; Gemini STT theo lượt mất 6,1 giây và sai nhẹ thuật ngữ; sherpa-onnx tại máy sai thuật ngữ IT. Quyết định này trái với "REST, không WebSocket" và "Gemini STT theo lượt" của kiến trúc v2, trái với "streaming audio" ngoài phạm vi của #25; spec (kiến trúc v2, API spec 4.6) chưa sửa, người dùng tự sửa ở repo tài liệu. #63 đóng "not planned"; #85 còn mở, code spike ở commit `42ed60d` (chưa push).
- **Triển khai AWS** (người dùng chốt 18/12/2026, issue #101): TTS trên AWS: **Gemini TTS gói free** làm mặc định (`AI_TTS_PROVIDER=gemini`, khoảng 10 lần TTS mỗi ngày, tức khoảng 1 buổi có giọng đọc, hết lượt thì hiện chữ); **khi demo dùng VieNeu chạy trên laptop có GPU của người dùng, gọi qua Cloudflare Tunnel** (người dùng chốt 23/12/2026, thay "Gemini TTS key trả phí" ngày 18/12). Không thuê máy GPU. Các hướng đã thử và loại ngày 23/12: Google Cloud TTS (#115, đóng not planned) bắt nạp trước 800.000 đ; Piper (`vi_VN-vais1000-medium`) nhanh nhưng giọng dở; giọng có sẵn của trình duyệt dở; Vbee Batch giọng tốt nhưng chậm 2,4 đến 8,8 giây mỗi câu (gói VIP không có Realtime), có thể dùng sau để tạo sẵn audio; VieNeu CPU chỉ đủ khoảng 1 người; máy GPU AWS khoảng 0,74 USD/giờ. PostgreSQL chạy trong container, dữ liệu trên EBS (không dùng RDS); CV giữ trên volume, đặt trên EBS (không dùng S3). Tên miền **`aoiplatform.io.vn`** (người dùng mua ở iNET ngày 23/12/2026, 1 năm), DNS ở Cloudflare; production `DOMAIN=aoiplatform.io.vn`, staging `staging.aoiplatform.io.vn`, tunnel khi demo `tts.aoiplatform.io.vn`. Hai EC2 riêng, đều `t3.small`: production chạy 24/7, staging tắt khi không dùng (người dùng chốt 23/12/2026: production `t3.small` thay `t3.medium`, tài khoản AWS ở lại gói Free, hết hạn 14/03/2027). Ngân sách 50–100 USD/tháng, chưa tính Gemini. Người dùng duyệt toàn bộ các phần đề xuất ngày 23/12/2026: region `ap-southeast-1`; một VPC, một subnet public, không NAT; SG chỉ mở 80/443; production `t3.medium`, staging `t3.small`, ổ EBS dữ liệu riêng; Cloudflare DNS only (không bật proxy); không SSH, dùng SSM Session Manager; secret ở Parameter Store (SecureString); deploy qua GitHub OIDC, ECR, SSM Run Command; log CloudWatch; snapshot hằng ngày (người dùng chốt 29/12/2026: bỏ `pg_dump` lên S3, #108); AWS Budgets; staging tự tắt; uptime check miễn phí. Không dùng SMTP ở v1.0.0 (người dùng chốt 23/12): app không gửi email, HR tự gửi link phiên. Thiết kế ở `aoi docs/docs/aoi-aws-deploy/AOI-deployment-aws.md`, cùng sơ đồ `AOI-deployment-aws.drawio`.
- Gói miễn phí của Gemini: Google dùng dữ liệu để cải thiện sản phẩm. Trước khi dùng với ứng viên thật phải chuyển sang gói trả phí (đề xuất từ spike, chưa có quyết định về thời điểm).
- Không thêm `requirements.txt` hay đổi package manager chỉ vì đề xuất cũ trước khi dùng template; đánh giá theo cấu trúc thực tế và xin duyệt.
- Việc đã clone/chưa có diff code không phải bằng chứng app, database hoặc test chạy thành công.
- Frontend có thêm prototype giao diện luồng Candidate vào phỏng vấn (các route `/prototype/*` và `frontend/src/components/Prototype/`), dùng dữ liệu giả, không gọi backend; riêng `interview` có chế độ Live gọi endpoint demo (issue #51). Đây chưa phải nghiệp vụ AOI hoàn chỉnh; mục đích và phạm vi MVP chưa được người dùng xác nhận. Chi tiết và trạng thái Git xem handoff.md.

## 4. Bản đồ thư mục

- `backend/`, `frontend/`: source ứng dụng và test tương ứng. `frontend/src/routes/prototype*` và `frontend/src/components/Prototype/` là phần prototype giao diện.
- `packages/react-email/`: template email dùng chung.
- `scripts/`: script của template.
- `.github/`: CI/CD đã có; chưa phải cấu hình deploy AOI đã chốt.
- `.agents/` và `.claude/`: skills/hỗ trợ riêng của công cụ đã có trong template; giữ nguyên.
- `control/`: kit được copy nguyên cấu trúc, dùng chung cho toàn AOI; các role là playbook, không tự tạo nhiều agent.
- `control/entries/project-context.md`: thông tin lâu dài và các quyết định.
- `control/entries/handoff.md`: trạng thái mới nhất, kiểm tra thực tế, bước tiếp theo.
- Không có thư mục tài liệu trong repo code. Bản copy `docs/` cũ (09/11) đã bị xóa ngày 16/11/2026 theo yêu cầu người dùng vì quá cũ; dòng `/docs/` trong `.gitignore` được giữ để không ai copy tài liệu vào lại. Đọc tài liệu ở repo tài liệu (mục 5); khi máy không có repo đó, hỏi người dùng.

## 5. Tài liệu và các điểm cần làm rõ

Đường dẫn bên dưới tính từ root repo tài liệu `aoi docs/`.

**Bản mới nhất: `docs/aoi-spec-v2/`** (người dùng xác nhận 16/11/2026). Đọc ở đây trước:
- `AOI-api-spec-v0.1.md`: đặc tả API MVP, ma trận quyền, quy tắc đã chốt (mục 7), mã lỗi; mỗi endpoint ghi số issue GitHub.
- `AOI-database-design-description-v0.2.md`, `AOI-database-draft-v0.2.dbml`: DB v0.2, **nguồn đúng khi tài liệu mâu thuẫn**.
- `AOI-architecture-mvp-v2-details.md`, `AOI-system-architecture-mvp-v2.drawio`: kiến trúc v2.
- `AOI-use-case-moscow.md`, `uc-description.md`: phạm vi MVP theo MoSCoW và mô tả UC.
- `business-rules-and-flows.md`: nghiệp vụ đầy đủ; phạm vi MVP xem MoSCoW mục 5 và API spec mục 7.

**Tài liệu cũ hơn, còn ở `docs/`:** `AOI-case-study.md` (đề bài gốc), `basic-project-requirements.md` (FR/NFR, có NFR-07 phân lớp Router–Schema–Model–Service–Repository và DI), `02-architecture-mvp.md` và các sơ đồ kiến trúc cũ, DB v0.1. Chỉ dùng làm tham khảo; khi khác `aoi-spec-v2/` thì theo `aoi-spec-v2/`.

Các khác biệt cũ (Vbee, ViStreamASR, candidate xem báo cáo AI…) đã được giải quyết bởi DB v0.2, kiến trúc v2 và MoSCoW; không còn áp dụng. Điểm còn mở xem handoff.md mục 4.6. Không tự sửa tài liệu thiết kế trong task khác.

## 6. Task backend

Task ban đầu “Backend Project Initialization” đã hoàn tất trên nền template (kiểm chứng 16/11, chi tiết ở handoff mục 4.3):
1. FastAPI chạy được: `fastapi run` cổng 8000, `/docs` mở được (issue #7).
2. Phân lớp Router, Schema, Model, Service, Repository, DI ở `api/deps.py` (issue #7).
3. Kết nối PostgreSQL xác minh bằng `SELECT 1` trong health check: 200 khi DB chạy, 503 khi dừng DB (issue #7).
4. `.env.example` an toàn, `.env` bỏ tracking (15/11).
5. API health check `GET /api/v1/utils/health-check/` (issue #7).

Sau đó: model và migration DB v0.2 (#8), đổi tên app thành AOI (#9), lớp AI services Gemini và bản giả (#10, merge 22/11). Demo giọng nói và giới hạn AI (#51) đã merge 23/11 (PR #52). Spike VieNeu-TTS (#53) đã merge 23/11 (PR #54). VieNeu-TTS làm TTS chính (#55) đã merge 23/11 (PR #56). M0 Setup đã xong 23/11 (10/10 issue). Đang làm M1 Auth and roles: #11 đã merge 23/11 (PR #58), #12 đã merge 30/11 (PR #59), #13 đã merge 30/11 (PR #60), còn #30. Mỗi issue xin duyệt trước khi tạo nhánh và code. Cây backend tự dựng ở trao đổi trước không còn dùng.

## 7. Những đề xuất chưa được phép thực hiện

- Chạy template, cài dependency, khởi tạo database hoặc áp dụng migration.
- Thay giá trị bí mật local, cài dependency hoặc khởi động dịch vụ. Việc tạo examples và bỏ Git tracking đã được duyệt/thực hiện trong task environment; không bao gồm đổi credentials local.
- Thực sự triển khai qua FastAPI Cloud hoặc Docker Compose. Đổi nhánh và chuyển deploy.yml sang thủ công đã được duyệt trong task hiện tại; không cấp phép chạy deploy.
- Đổi tên template trong `frontend/README.md`, `backend/README.md`, tài liệu dev/deploy, `.vscode/launch.json` (`README.md` ở root đã thay ở PR #61) (để ngoài #9; tên hiển thị trong app đã đổi ở #9, Items mẫu đã gỡ ở #8).
- Bổ sung phân quyền ngoài #11, #12 và #13, API nghiệp vụ AOI, WebSocket, tính năng dùng AI hoặc worker khi chưa có issue được duyệt (phân lớp đã làm ở #7, bảng DB v0.2 ở #8, lớp AI services ở #10).
- Gọi Gemini hoặc Vbee thật (tốn hạn mức, gửi dữ liệu ra ngoài) ngoài phạm vi đã duyệt; không in, chép hay commit giá trị `GEMINI_API_KEY`, `VBEE_APP_ID`, `VBEE_TOKEN`.
- Tải thêm model AI chạy tại chỗ (ngoài VieNeu-TTS đã duyệt trong #53) khi chưa được duyệt; không tải gì vào ổ C, dùng `D:/App`.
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

- Default branch trên GitHub (nhatnhm1405/aoi-platform) là `develop`; local `origin/HEAD` -> `origin/develop` (kiểm tra 22/11/2026). `main` vẫn là nhánh production. Ngày 22/11 không còn PR Dependabot nào mở; ngày 23/11 PR #52 (#51), #54 (#53) và #56 (#55) đã merge.
- Mô hình nhánh (người dùng chốt 15/11/2026): `main` (production), `staging`, `develop`, `feature/*` tách từ `develop`, `hotfix/*` tách từ `main`. Không commit trực tiếp lên `main`/`staging`/`develop`. Thứ tự: `develop` -> `staging` -> `main`, mỗi bước bằng PR (người dùng chốt 30/11/2026). Chi tiết ở `control/rules/git.md`.
- `develop` và `staging` được tạo từ `main` tại `bd4940c` và đã push lên GitHub ngày 15/11.
- CI: filter `push` của playwright, test-backend, test-docker-compose, zizmor và filter `pull_request_target` của guard-dependencies gồm `main`, `staging`, `develop`. #102 (23/12) xóa `deploy.yml` (FastAPI Cloud) và `deploy-docker-compose.yml` (template); `deployment.md` ghi cách deploy thủ công lên AWS cho tới khi #106 có workflow mới.
- Việc đổi branch không tự commit/push các sửa đổi source/config. Phải xin phép trước khi xuất bản các file local.
- Docker Compose deploy workflow đã chạy thủ công từ template và chưa được chạy/cấu hình runner trong task này.
- Dependency: #104 (23/12) nâng các bản nhỏ. TypeScript 6 -> 7 và `@hookform/resolvers` 6 -> 7 để sau v1.0.0 (người dùng duyệt 23/12); TypeScript 7 làm hỏng bộ sinh API client `openapi-ts`.
- Dependabot Alerts API trả 403 với thông báo alerts đang tắt; không kết luận không có lỗ hổng. Chưa bật tính năng hoặc thay quyền.
