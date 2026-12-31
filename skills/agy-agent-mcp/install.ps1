param(
    [string]$Scope = "user",          # user = mọi project | project = chỉ project hiện tại (ghi .mcp.json)
    [string]$ProjectDir = ""          # dùng khi Scope=project
)
$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$dest = Join-Path $env:USERPROFILE ".claude\mcp\agy-agent"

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
Copy-Item (Join-Path $src "agy_server.py"), (Join-Path $src "agy-readonly.json") $dest -Force
$skillDest = Join-Path $env:USERPROFILE ".claude\skills\agy-agent"
New-Item -ItemType Directory -Force $skillDest | Out-Null
Copy-Item (Join-Path $src "SKILL.md") $skillDest -Force

Write-Host "== [4/5] Kiểm tra agy CLI ==" -ForegroundColor Cyan
if (Get-Command agy -ErrorAction SilentlyContinue) { Write-Host "agy OK" }
else { Write-Warning "Chưa thấy 'agy' trong PATH. Hãy cài agy CLI và đăng nhập, hoặc đặt biến môi trường AGY_BIN." }

Write-Host "== [5/5] Đăng ký MCP với Claude Code (scope: $Scope) ==" -ForegroundColor Cyan
$server = ($dest -replace '\\', '/') + "/agy_server.py"
$settings = ($dest -replace '\\', '/') + "/agy-readonly.json"
$pyFwd = $py -replace '\\', '/'
$env = @{
    AGY_ANALYZE_FLAGS    = "--mode plan --sandbox"
    AGY_EXEC_FLAGS       = "--mode accept-edits"
    AGY_ANALYZE_SETTINGS = $settings
}

if ($Scope -eq "project") {
    if (-not $ProjectDir) { $ProjectDir = (Get-Location).Path }
    $file = Join-Path $ProjectDir ".mcp.json"
    $json = if (Test-Path $file) { Get-Content $file -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
    if (-not $json.mcpServers) { $json | Add-Member mcpServers ([pscustomobject]@{}) }
    $entry = [pscustomobject]@{ command = $pyFwd; args = @($server); env = [pscustomobject]$env }
    $json.mcpServers | Add-Member "agy-agent" $entry -Force
    $json | ConvertTo-Json -Depth 10 | Set-Content $file -Encoding utf8
    Write-Host "Đã ghi $file"
}
else {
    if (Get-Command claude -ErrorAction SilentlyContinue) {
        claude mcp remove agy-agent --scope user 2>$null | Out-Null
        $a = @("mcp", "add", "agy-agent", "--scope", "user")
        foreach ($k in $env.Keys) { $a += @("-e", "$k=$($env[$k])") }
        $a += @("--", $pyFwd, $server)
        & claude @a
    }
    else {
        Write-Warning "Không thấy lệnh 'claude'. Thêm tay đoạn sau vào .mcp.json:"
        @{ mcpServers = @{ "agy-agent" = @{ command = $pyFwd; args = @($server); env = $env } } } | ConvertTo-Json -Depth 10
    }
}

Write-Host "`nXong. Khởi động lại Claude Code, gõ /mcp để kiểm tra 'agy-agent' đã connected." -ForegroundColor Green
