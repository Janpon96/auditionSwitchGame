param(
    [string]$Scope = "user",          # user = mọi project | project = chỉ project hiện tại (ghi .mcp.json)
    [string]$ProjectDir = "",         # dùng khi Scope=project
    [ValidateSet("", "elevated", "unelevated")]
    [string]$WindowsSandbox = ""      # trống = theo config.toml của Codex (xem README)
)
$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$dest = Join-Path $env:USERPROFILE ".claude\mcp\codex-agent"

Write-Host "== [1/5] Tìm Python 3.10+ ==" -ForegroundColor Cyan
$py = $null
foreach ($c in @("python", "py")) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd) {
        $v = & $cmd.Source -c "import sys;print(sys.version_info>=(3,10))" 2>$null
        if ($v -eq "True") { $py = (& $cmd.Source -c "import sys;print(sys.executable)").Trim(); break }
    }
}
if (-not $py) { throw "Không thấy Python 3.10+. Cài từ https://www.python.org/downloads/ (tick 'Add to PATH') rồi chạy lại." }
Write-Host "Python: $py"

Write-Host "== [2/5] Cài thư viện mcp ==" -ForegroundColor Cyan
& $py -m pip install --quiet -r (Join-Path $src "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install thất bại" }

Write-Host "== [3/5] Copy file vào $dest ==" -ForegroundColor Cyan
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $src "codex_server.py") $dest -Force
$skillDest = Join-Path $env:USERPROFILE ".claude\skills\codex-agent"
New-Item -ItemType Directory -Force $skillDest | Out-Null
Copy-Item (Join-Path $src "SKILL.md") $skillDest -Force

Write-Host "== [4/5] Kiểm tra Codex CLI ==" -ForegroundColor Cyan
$codex = Get-Command codex -ErrorAction SilentlyContinue
if ($codex) { Write-Host "codex: $($codex.Source)"; & $codex.Source login status }
else { Write-Warning "Chưa thấy 'codex' trong PATH. Cài Codex CLI và đăng nhập, hoặc đặt biến môi trường CODEX_BIN." }

Write-Host "== [5/5] Đăng ký MCP với Claude Code (scope: $Scope) ==" -ForegroundColor Cyan
$server = ($dest -replace '\\', '/') + "/codex_server.py"
$pyFwd = $py -replace '\\', '/'
$entry = [pscustomobject]@{ command = $pyFwd; args = @($server) }
$envArgs = @()
if ($WindowsSandbox) {
    $entry | Add-Member env ([pscustomobject]@{ CODEX_WINDOWS_SANDBOX = $WindowsSandbox })
    $envArgs = @("-e", "CODEX_WINDOWS_SANDBOX=$WindowsSandbox")
}

if ($Scope -eq "project") {
    if (-not $ProjectDir) { $ProjectDir = (Get-Location).Path }
    $file = Join-Path $ProjectDir ".mcp.json"
    $json = if (Test-Path $file) { Get-Content $file -Raw -Encoding utf8 | ConvertFrom-Json } else { [pscustomobject]@{} }
    if (-not $json.mcpServers) { $json | Add-Member mcpServers ([pscustomobject]@{}) }
    $json.mcpServers | Add-Member "codex-agent" $entry -Force
    # Ghi UTF-8 KHÔNG BOM: một số trình đọc JSON không chịu BOM.
    [System.IO.File]::WriteAllText($file, ($json | ConvertTo-Json -Depth 10))
    Write-Host "Đã ghi $file"
}
elseif (Get-Command claude -ErrorAction SilentlyContinue) {
    $ErrorActionPreference = "Continue"
    claude mcp remove codex-agent --scope user 2>$null | Out-Null
    & claude mcp add codex-agent --scope user @envArgs -- $pyFwd $server
}
else {
    Write-Warning "Không thấy lệnh 'claude'. Thêm tay đoạn sau vào .mcp.json:"
    @{ mcpServers = @{ "codex-agent" = $entry } } | ConvertTo-Json -Depth 10
}

Write-Host "`nXong. Khởi động lại Claude Code, gõ /mcp để kiểm tra 'codex-agent' đã connected." -ForegroundColor Green
