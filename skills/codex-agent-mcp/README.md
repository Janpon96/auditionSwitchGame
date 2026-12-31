# codex-agent MCP

MCP server (Python, FastMCP) bọc `codex exec` để Claude Code giao việc phân tích / thực thi cho Codex.

## Nội dung gói
| File | Vai trò |
|---|---|
| `codex_server.py` | MCP server: `codex_models`, `codex_analyze`, `codex_execute` |
| `test_codex_server.py` | Test phần dựng lệnh và đọc kết quả (không gọi Codex) |
| `SKILL.md` | Hướng dẫn điều phối cho Claude (cài vào `~/.claude/skills/codex-agent`) |
| `requirements.txt` | `mcp` |
| `install.bat` / `install.ps1` | Cài tự động |

## Yêu cầu
- Windows + PowerShell, Python 3.10+
- Codex CLI đã đăng nhập (`codex login status`), hoặc đặt `CODEX_BIN`
- Claude Code

## Cài
```
install.bat                              (mọi project)
install.bat project "D:\path\to\project" (chỉ một project, ghi .mcp.json)
```
Khởi động lại Claude Code, gõ `/mcp`, thấy `codex-agent` connected.

Máy bị lỗi sandbox thì xem mục "Lỗi sandbox trên Windows".

## Biến môi trường
| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CODEX_BIN` | `codex` | Đường dẫn Codex |
| `CODEX_EXTRA_FLAGS` | (trống) | Cờ thêm cho `codex exec`, ví dụ `--profile ten` |
| `CODEX_ANALYZE_TIMEOUT` | `900` | Giây |
| `CODEX_EXEC_TIMEOUT` | `1800` | Giây |
| `CODEX_WINDOWS_SANDBOX` | (trống) | `elevated` hoặc `unelevated`, ghi đè `windows.sandbox` cho riêng MCP này |

## Lỗi sandbox trên Windows
Dấu hiệu: Codex trả lời rằng không đọc được file, log có `windows sandbox: orchestrator_helper_launch_failed` hoặc `CreateProcessWithLogonW failed`. Đây là lỗi của chế độ `elevated`. Phương án dự phòng:
```
install.bat unelevated
install.bat project "D:\path" unelevated
```
Thử `codex update` trước: trên máy đã gặp lỗi này ở 0.147.0, cập nhật lên 0.174.0 thì `elevated` chạy lại được. Chỉ khi vẫn lỗi mới dùng `unelevated`; đó là sandbox **yếu hơn** (restricted token của tài khoản hiện tại), tuy `read-only` vẫn từ chối ghi file.

Không đặt `--dangerously-bypass-approvals-and-sandbox` vào `CODEX_EXTRA_FLAGS`: nó bỏ sandbox, và `codex_analyze` không còn chỉ đọc.

## Quyền
Có thể auto-allow công cụ chỉ đọc trong `.claude/settings.local.json`:
```json
{ "permissions": { "allow": ["mcp__codex-agent__codex_analyze"] } }
```
Không nên auto-allow `codex_execute` vì nó sửa file.

## Khác với agy-agent
- Phân quyền bằng sandbox của Codex (`read-only` / `workspace-write`), không cần file settings riêng.
- Làm tiếp bằng `session_id` cụ thể thay vì "phiên gần nhất", nên nhiều task không lẫn nhau.
- Task chỉ đọc chạy song song; task ghi bị khóa theo thư mục (khóa chỉ có tác dụng trong một server đang chạy).
- Không có bí danh model: dùng ID từ `codex_models`.

## Xử lý lỗi
- *Không tìm thấy codex*: thêm vào PATH hoặc đặt `CODEX_BIN`.
- *MCP không connected*: chạy `python codex_server.py`; thiếu module thì `python -m pip install mcp`.
- *`codex_execute` báo không phải git repo*: Codex yêu cầu git; chạy `git init` hoặc đổi `cwd`.
