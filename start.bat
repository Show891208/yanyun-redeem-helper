@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import pyautogui, pyperclip, PIL" >nul 2>&1
if %errorlevel% neq 0 (
    python -m pip install pyautogui pyperclip pillow
)
start "" pythonw "redeem_helper.pyw"
