@echo off
rem 停止 HomeTrace 本地数据库
"D:\pgsql\bin\pg_ctl.exe" -D "D:\pgsql\data" stop
pause
