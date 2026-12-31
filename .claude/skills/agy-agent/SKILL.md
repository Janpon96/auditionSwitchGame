---
name: agy-agent
description: Giao việc cho agy (Antigravity CLI) qua MCP server agy-agent — phân tích code chỉ đọc (agy_analyze), thực thi task có sửa file (agy_execute), liệt kê model (agy_models). Dùng khi muốn ủy quyền phân tích/triển khai cho model Gemini/Claude khác.
---

# agy-agent MCP

Workflow khuyến nghị: Claude lên kế hoạch → `agy_execute` thực thi trên git branch riêng → Claude review diff.

## Tools
| Tool | Mục đích | Tham số chính |
|---|---|---|
| `agy_models` | Liệt kê model và bí danh | – |
| `agy_analyze` | Đọc/phân tích code, **không sửa file** (plan + sandbox, timeout 900s) | `prompt`, `cwd`, `model`, `effort` |
| `agy_execute` | Thực thi task, **có sửa file** (accept-edits, timeout 1800s) | `task`, `cwd`, `model`, `effort`, `continue_last` |

- `model`: bí danh `flash` | `argon` | `opus` | `sonnet`, hoặc ID đầy đủ.
- `effort`: `low` | `medium` | `high` (mặc định medium) — ghép vào ID, vd `flash`+`medium` → `gemini-3.8-flash-medium`.
- `continue_last=true` tiếp tục phiên agy trước.

## Lưu ý
- Luôn commit/tạo branch trước khi gọi `agy_execute`.
- Output cắt ở 20000 ký tự.
- Nếu có `[CẢNH BÁO] agy bị từ chối quyền` thì kết quả có thể chưa đầy đủ.
