# 颐膳 YiShan · PowerShell 启动脚本
# 注意：Windows 默认禁止运行 .ps1，三种用法任选
#   1) 直接双击同目录下的 start.cmd（推荐，不受执行策略限制）
#   2) powershell -ExecutionPolicy Bypass -File .\start.ps1
#   3) 手动执行下面这一行命令
#
# 手动命令：
#   D:\ppyy\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8010

$ErrorActionPreference = 'Stop'
$py = 'D:\ppyy\python.exe'
$port = 8010
if ($args.Count -ge 1) { $port = [int]$args[0] }

if (-not (Test-Path $py)) {
    Write-Host "找不到 $py，请修改脚本里的路径" -ForegroundColor Red
    exit 1
}

Set-Location $PSScriptRoot
Write-Host ""
Write-Host "  颐膳 YiShan" -ForegroundColor Cyan
Write-Host "  老人端    http://127.0.0.1:$port/app/" -ForegroundColor Green
Write-Host "  配餐端    http://127.0.0.1:$port/app/cater.html" -ForegroundColor Green
Write-Host "  接口文档  http://127.0.0.1:$port/docs" -ForegroundColor Green
Write-Host ""
Write-Host "  演示账号  zhang / 123456    张阿姨（低钠、糖尿病、鱼类过敏）"
Write-Host "            wang  / 123456    王伯伯（软食、吞咽风险）"
Write-Host "            elder003 / 123456 有历史行为，推荐更准"
Write-Host ""
Write-Host "  端口被占用时：.\start.ps1 8020"
Write-Host "  按 Ctrl+C 停止" -ForegroundColor DarkGray
Write-Host ""

& $py -m uvicorn backend.main:app --host 127.0.0.1 --port $port
