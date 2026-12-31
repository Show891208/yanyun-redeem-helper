@echo off
chcp 65001 >nul
cd /d "%~dp0"
where uv >nul 2>&1 || set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>&1 || (
    echo 找不到 uv，正在自動安裝...
    powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
)
where uv >nul 2>&1 || (
    echo uv 自動安裝失敗，請在 PowerShell 手動執行以下指令，完成後重新開啟此檔：
    echo powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    pause
    exit /b 1
)
uv sync --no-dev --inexact --quiet
if %errorlevel% neq 0 (
    echo 安裝套件失敗，請檢查網路連線後重試。
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "redeem_helper.pyw"
