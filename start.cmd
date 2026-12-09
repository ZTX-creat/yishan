@echo off
title 颐膳 YiShan
cd /d "%~dp0"

set "PY=D:\ppyy\python.exe"
set "PORT=8010"
if not "%~1"=="" set "PORT=%~1"
if not exist "%PY%" goto nopy

echo ============================================
echo    颐膳 YiShan - 智慧康养膳食推荐系统
echo ============================================
echo.
echo    老人端    http://127.0.0.1:%PORT%/app/
echo    管理端    http://127.0.0.1:%PORT%/app/admin.html
echo    护理端    http://127.0.0.1:%PORT%/app/nurse.html
echo    配餐端    http://127.0.0.1:%PORT%/app/cater.html
echo    接口文档  http://127.0.0.1:%PORT%/docs
echo.
echo    演示账号  zhang / 123456     张阿姨（低钠、糖尿病、鱼类过敏）
echo              wang  / 123456     王伯伯（软食、吞咽风险）
echo              elder003 / 123456  有历史行为，推荐更准
echo              nurse01 / nurse123 护理端（档案、选餐、调整申请）
echo              cater01 / cater123 配餐端（份数、食材、特殊配餐）
echo              admin   / admin123   管理端（模型对比、审计日志）
echo.
echo    端口被占用时：start.cmd 8020
echo    按 Ctrl+C 停止服务
echo ============================================
echo.

"%PY%" -m uvicorn backend.main:app --host 127.0.0.1 --port %PORT%

echo.
echo 服务已停止。
pause
exit /b 0

:nopy
echo [错误] 找不到 %PY%
echo 请编辑本文件，把 PY 改成装了 FastAPI 的 python.exe 路径
pause
exit /b 1
