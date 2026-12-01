@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run_story.ps1" -Resume
echo.
echo Report: %~dp0logs\story_report.txt
pause
