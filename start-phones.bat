@echo off
rem Same as start.bat, and also gives phones an https address (Cloudflare, free).
rem Friends need the 4-digit code from Connect phones. The link works only while this window is open.
cd /d "%~dp0"
set TUNNEL=1
call start.bat
