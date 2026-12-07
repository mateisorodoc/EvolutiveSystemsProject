@echo off
cd /d "%~dp0.."
.venv\Scripts\python.exe presentation\capture_shots.py > presentation\capture_stdout.txt 2>&1
