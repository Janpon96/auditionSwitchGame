# agy-agent MCP

MCP server (Python, FastMCP) bọc `agy` CLI để Claude Code giao việc phân tích / thực thi cho agent khác.

## Nội dung gói
| File | Vai trò |
|---|---|
| `agy_server.py` | MCP server (3 tool: `agy_models`, `agy_analyze`, `agy_execute`) |
| `agy-readonly.json` | Settings quyền chỉ-đọc cho `agy_analyze` |
| `requirements.txt` | Phụ thuộc Python (`mcp`) |
| `SKILL.md` | Hướng dẫn sử dụng cho Claude (cài vào `~/.claude/skills/agy-agent`) |
| `install.bat` / `install.ps1` | Cài tự động bằng 1 click |

## Yêu cầu
- Windows + PowerShell, Python 3.10+ (có trong PATH)
- `agy` CLI đã cài và đăng nhập (hoặc đặt `AGY_BIN` = đường dẫn exe)
- Claude Code (lệnh `claude`)

## Cài trên máy mới
1. Copy cả thư mục `agy-agent-mcp` sang máy đó.
2. **Double-click `install.bat`** → cài `mcp`, copy file vào `%USERPROFILE%\.claude\mcp\agy-agent`, đăng ký MCP ở user scope (dùng được mọi project), cài skill.
3. Khởi động lại Claude Code, gõ `/mcp` → thấy `agy-agent` connected.

Chỉ cho một project (ghi `.mcp.json` vào project):
```
install.bat project "D:\path\to\project"
```

## Biến môi trường (cấu hình trong MCP env)
| Biến | Mặc định cài đặt | Ý nghĩa |
|---|---|---|
| `AGY_BIN` | `agy` | Đường dẫn agy |
| `AGY_ANALYZE_FLAGS` | `--mode plan --sandbox` | Cờ cho analyze |
| `AGY_EXEC_FLAGS` | `--mode accept-edits` | Cờ cho execute |
| `AGY_ANALYZE_SETTINGS` | `.../agy-readonly.json` | Settings giới hạn quyền analyze |
| `AGY_EXEC_SETTINGS` | (trống) | Settings riêng cho execute |

Bí danh model sửa trong `FAMILIES` của `agy_server.py`.

## Cho phép không hỏi quyền
Thêm vào `.claude/settings.local.json` của project:
```json
{ "permissions": { "allow": ["mcp__agy-agent__agy_analyze"] } }
```
(Không nên auto-allow `agy_execute` vì nó sửa file.)

## Xử lý lỗi
- *Không tìm thấy agy*: thêm vào PATH hoặc đặt `AGY_BIN`.
- *MCP không connected*: chạy thử `python agy_server.py`; thiếu module → `pip install mcp`.
- *Không thấy lệnh `claude` khi cài*: script in sẵn JSON, dán vào `.mcp.json`.
