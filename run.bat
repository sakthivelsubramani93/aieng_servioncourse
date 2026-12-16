@echo off
cd /d "%~dp0"
python agent.py < queries.txt
pause
