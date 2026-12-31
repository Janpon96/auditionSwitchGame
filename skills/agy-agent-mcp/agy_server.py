import os, json, shlex, subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("agy-agent")

AGY = os.environ.get("AGY_BIN", "agy")
ANALYZE_FLAGS = shlex.split(os.environ.get("AGY_ANALYZE_FLAGS", ""))
EXEC_FLAGS = shlex.split(os.environ.get("AGY_EXEC_FLAGS", ""))
ANALYZE_SETTINGS = os.environ.get("AGY_ANALYZE_SETTINGS", "")
EXEC_SETTINGS = os.environ.get("AGY_EXEC_SETTINGS", "")
MAX_OUT = 20000
LEVELS = {"low", "medium", "high"}

# Bí danh họ model -> tiền tố ID (mức suy luận được ghép vào sau)
FAMILIES = {
    "flash": "gemini-3.8-flash",
    "argon": "gemini-4-argon",
    "opus": "claude-opus-5-5",
    "sonnet": "claude-sonnet-5-5",
}


def resolve_model(model, effort):
    """flash + medium -> gemini-3.8-flash-medium. ID đầy đủ thì giữ nguyên."""
    if not model:
        return ""
    if model in FAMILIES:
        level = effort or "medium"
        if level not in LEVELS:
            raise ValueError(f"effort phải là một trong {sorted(LEVELS)}")
        return f"{FAMILIES[model]}-{level}"
    return model


def parse_stream(stdout):
    """Đọc output stream-json của agy. Trả về (text, result_event)."""
    deltas, result = {}, None
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("event") == "step_update":
            su = ev.get("step_update", {})
            if su.get("step_type") == "agent_response" and su.get("text_delta"):
                deltas.setdefault(su.get("step_index", 0), []).append(su["text_delta"])
        elif ev.get("event") == "result":
            result = ev.get("result", {})
    streamed = "".join("".join(deltas[k]) for k in sorted(deltas))
    return streamed, result


def run(prompt, cwd, flags, timeout, model="", effort="", continue_last=False):
    cmd = [AGY, *flags]
    try:
        mid = resolve_model(model, effort)
    except ValueError as e:
        return str(e)
    if mid:
        cmd += ["--model", mid]
    if continue_last:
        cmd += ["--continue"]
    cmd += ["--output-format", "stream-json", "-p", prompt]

    try:
        r = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return f"TIMEOUT sau {timeout}s"
    except FileNotFoundError:
        return "Không tìm thấy agy. Kiểm tra PATH hoặc đặt AGY_BIN."

    raw = (r.stdout or "").strip()
    streamed, res = parse_stream(raw)
    if res is None:
        out = raw  # không đọc được stream-json thì trả nguyên bản
    else:
        out = (res.get("response") or streamed).strip()
        denied = res.get("denied_actions") or []
        if denied:
            names = ", ".join(d.get("display_name") or d.get("action", "?") for d in denied)
            out = (f"[CẢNH BÁO] agy bị từ chối quyền: {names}. "
                   f"Kết quả có thể thiếu hoặc chưa hoàn thành.\n\n") + out
        if res.get("status") not in (None, "SUCCESS"):
            out = f"[status {res.get('status')}]\n" + out
    if r.stderr.strip():
        out += "\n[stderr]\n" + r.stderr.strip()
    if r.returncode != 0:
        out = f"[exit code {r.returncode}]\n" + out
    return out[:MAX_OUT] + ("\n...[đã cắt bớt]" if len(out) > MAX_OUT else "")


@mcp.tool()
def agy_models() -> str:
    """Liệt kê model khả dụng và các bí danh đã cấu hình."""
    r = subprocess.run([AGY, "models"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return f"Bí danh: {json.dumps(FAMILIES, ensure_ascii=False)}\n\n{r.stdout.strip()}"


@mcp.tool()
def agy_analyze(prompt: str, cwd: str = ".", model: str = "", effort: str = "") -> str:
    """Cho agy đọc code/dữ liệu trong cwd, trả phân tích có cấu trúc (chỉ đọc).
    model: flash | argon | opus | sonnet hoặc ID đầy đủ. effort: low | medium | high."""
    p = (prompt + "\n\nChỉ đọc và phân tích, KHÔNG sửa file. "
         "Chỉ dùng các công cụ list_dir, find_by_name, grep_search, view_file; "
         "KHÔNG dùng run_command. Trả lời ngắn gọn, có cấu trúc.")
    flags = list(ANALYZE_FLAGS)
    if ANALYZE_SETTINGS:
        flags += ["--settings", ANALYZE_SETTINGS]
    return run(p, cwd, flags, 900, model, effort)


@mcp.tool()
def agy_execute(task: str, cwd: str = ".", model: str = "", effort: str = "",
                continue_last: bool = False) -> str:
    """Giao task đã lên kế hoạch cho agy thực thi (có thể sửa file). Dùng trên git branch riêng."""
    p = task + "\n\nKhi xong, liệt kê các file đã thay đổi và những gì chưa hoàn thành."
    flags = list(EXEC_FLAGS)
    if EXEC_SETTINGS:
        flags += ["--settings", EXEC_SETTINGS]
    return run(p, cwd, flags, 1800, model, effort, continue_last)


if __name__ == "__main__":
    mcp.run()