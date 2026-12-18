@echo off
cd /d %~dp0
if not exist clips mkdir clips
venv\Scripts\python.exe live.py --save clips\stream_%date:~-4%%date:~3,2%%date:~0,2%_%time:~0,2%%time:~3,2%.mp4
