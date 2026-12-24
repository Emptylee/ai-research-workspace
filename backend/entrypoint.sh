#!/bin/sh
set -e

# 幂等的启动检查：已是最新版本则不执行任何 DDL。
alembic upgrade head

# exec 替换当前进程，让 uvicorn 成为 PID 1，正确接收容器信号。
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
