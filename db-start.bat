@echo off
rem 启动 HomeTrace 本地数据库（便携版 PostgreSQL）
"D:\pgsql\bin\pg_ctl.exe" -D "D:\pgsql\data" -l "D:\pgsql\data\db.log" start
if errorlevel 1 (
    echo 数据库可能已经在运行，或启动失败，请看上面的提示。
)
pause
