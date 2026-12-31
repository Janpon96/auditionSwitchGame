"""MCP server bọc Codex CLI (`codex exec`) để Claude Code điều phối task cho agent Codex.

Luồng: tool -> dựng lệnh codex -> gửi prompt qua stdin -> đọc sự kiện JSONL -> trả text + session_id.
Prompt đi qua stdin để không bị giới hạn độ dài / lỗi dấu nháy trên dòng lệnh Windows.
"""
import asyncio
import json
import os
import re
import shlex
import shutil
import subprocess

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("codex-agent")

CODEX = os.environ.get("CODEX_BIN", "codex")
EXTRA_FLAGS = shlex.split(os.environ.get("CODEX_EXTRA_FLAGS", ""))
# Trống = theo config.toml của Codex. "unelevated" dùng khi sandbox "elevated" của máy bị hỏng (xem README).
WINDOWS_SANDBOX = os.environ.get("CODEX_WINDOWS_SANDBOX", "")
ANALYZE_TIMEOUT = int(os.environ.get("CODEX_ANALYZE_TIMEOUT", "900"))
EXEC_TIMEOUT = int(os.environ.get("CODEX_EXEC_TIMEOUT", "1800"))
MAX_OUT = 20000
EFFORTS = {"low", "medium", "high", "xhigh", "max", "ultra"}
SESSION_RE = re.compile(r"^[0-9a-fA-F-]{36}$")

# Mỗi thư mục chỉ cho một task GHI chạy tại một thời điểm, để hai agent không sửa đè nhau.
_write_locks = {}


def build_command(sandbox, cwd, model="", effort="", session_id="", skip_git_check=False):
    """Dựng lệnh codex. Ném ValueError khi tham số sai. Cờ chung phải đứng TRƯỚC 'resume'."""
    if effort and effort not in EFFORTS:
        raise ValueError(f"effort phải là một trong {sorted(EFFORTS)}")
    if session_id and not SESSION_RE.match(session_id):
        raise ValueError("session_id phải là UUID do tool trả về")

    cmd = [shutil.which(CODEX) or CODEX, "exec", "--sandbox", sandbox, "-C", cwd, *EXTRA_FLAGS]
    if WINDOWS_SANDBOX:
        if WINDOWS_SANDBOX not in ("elevated", "unelevated"):
            raise ValueError("CODEX_WINDOWS_SANDBOX phải là elevated hoặc unelevated")
        cmd += ["-c", f'windows.sandbox="{WINDOWS_SANDBOX}"']
    if model:
        cmd += ["--model", model]
    if effort:
        cmd += ["-c", f'model_reasoning_effort="{effort}"']
    if skip_git_check:
        cmd += ["--skip-git-repo-check"]
    if session_id:
        cmd += ["resume", "--json", session_id, "-"]
    else:
        cmd += ["--json", "-"]
    return cmd


def parse_events(stdout):
    """Đọc JSONL của codex. Trả về (session_id, text, warnings, error)."""
    session_id, messages, warnings, error = "", [], [], ""
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "thread.started":
            session_id = event.get("thread_id", "")
        elif kind == "item.completed":
            item = event.get("item", {})
            if item.get("type") == "agent_message":
                messages.append(item.get("text", ""))
            elif item.get("type") == "error":  # cảnh báo không làm hỏng lượt chạy
                warnings.append(item.get("message", ""))
        elif kind == "turn.failed":
            error = (event.get("error") or {}).get("message", "turn failed")
        elif kind == "error":
            error = event.get("message", "error")
    return session_id, "\n\n".join(m for m in messages if m).strip(), warnings, error


def kill_tree(process):
    """Hết giờ thì tắt cả cây tiến trình: codex có sinh tiến trình con."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.kill()


def format_result(stdout, stderr, returncode):
    session_id, text, warnings, error = parse_events(stdout)
    parts = []
    if returncode != 0 or error:
        parts.append(f"[LỖI] exit code {returncode}. {error}".strip())
        if not text and stderr.strip():
            parts.append("[stderr]\n" + stderr.strip()[-3000:])
    parts.append(text or "(codex không trả lời)")
    if warnings:
        parts.append("[cảnh báo của codex]\n" + "\n".join(sorted(set(warnings))))
    body = "\n\n".join(parts)
    if len(body) > MAX_OUT:
        body = body[:MAX_OUT] + "\n...[đã cắt bớt]"
    # session_id đặt đầu để không bao giờ bị cắt mất.
    return (f"session_id: {session_id}\n\n" if session_id else "") + body


def run_blocking(cmd, prompt, cwd, timeout):
    try:
        process = subprocess.Popen(
            cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        return "Không tìm thấy codex. Kiểm tra PATH hoặc đặt CODEX_BIN."
    try:
        stdout, stderr = process.communicate(prompt, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        stdout, stderr = process.communicate()
        return f"TIMEOUT sau {timeout}s\n\n" + format_result(stdout, stderr, -1)
    return format_result(stdout, stderr, process.returncode)


async def run(sandbox, prompt, cwd, timeout, model, effort, session_id, skip_git_check):
    cwd = os.path.abspath(cwd)
    if not os.path.isdir(cwd):
        return f"Không có thư mục: {cwd}"
    try:
        cmd = build_command(sandbox, cwd, model, effort, session_id, skip_git_check)
    except ValueError as error:
        return str(error)
    # Chạy ở thread riêng để nhiều task chỉ đọc chạy song song được.
    return await asyncio.to_thread(run_blocking, cmd, prompt, cwd, timeout)


@mcp.tool()
def codex_models() -> str:
    """Liệt kê model Codex khả dụng và mức effort của từng model."""
    r = subprocess.run([shutil.which(CODEX) or CODEX, "debug", "models"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return "Không đọc được danh sách model:\n" + (r.stdout or r.stderr).strip()[:2000]
    models = data.get("models", []) if isinstance(data, dict) else data
    lines = []
    for m in models:
        efforts = ", ".join(x.get("effort", "?") for x in m.get("supported_reasoning_levels", []))
        hidden = "" if m.get("visibility") == "list" else " (ẩn trong danh sách chính)"
        lines.append(f"{m.get('slug')}{hidden}: {efforts}")
    return "Để trống model = dùng model mặc định trong config của Codex.\n" + "\n".join(lines)


@mcp.tool()
async def codex_analyze(prompt: str, cwd: str = ".", model: str = "", effort: str = "",
                        session_id: str = "") -> str:
    """Cho Codex đọc code trong cwd và trả phân tích, sandbox CHỈ ĐỌC. Gọi song song được.
    session_id: truyền lại id của lần trước để hỏi tiếp trong cùng phiên."""
    p = prompt + "\n\nChỉ đọc và phân tích, KHÔNG sửa file. Trả lời ngắn gọn, có cấu trúc."
    return await run("read-only", p, cwd, ANALYZE_TIMEOUT, model, effort, session_id, True)


@mcp.tool()
async def codex_execute(task: str, cwd: str = ".", model: str = "", effort: str = "",
                        session_id: str = "") -> str:
    """Giao task đã lên kế hoạch cho Codex thực thi (sửa file trong cwd, sandbox workspace-write).
    Dùng trên git branch riêng; cwd phải là git repo. session_id: làm tiếp phiên trước."""
    key = os.path.normcase(os.path.abspath(cwd))
    lock = _write_locks.setdefault(key, asyncio.Lock())
    if lock.locked():
        return "Đang có một task ghi khác chạy trong thư mục này. Đợi xong hoặc dùng git worktree riêng."
    p = task + "\n\nKhi xong, liệt kê các file đã thay đổi, cách đã kiểm tra, và những gì chưa hoàn thành."
    async with lock:
        return await run("workspace-write", p, cwd, EXEC_TIMEOUT, model, effort, session_id, False)


if __name__ == "__main__":
    mcp.run()
