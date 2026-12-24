#!/usr/bin/env bash
# 一键启动入口：检查 Docker、准备 .env、启动服务、等待健康检查、打印地址。
set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1" >&2; }

# 切到项目根目录（脚本在 scripts/ 下）
cd "$(dirname "$0")/.."

# 1. 检查 Docker 是否可用（OrbStack 也提供 docker 命令，无需单独检测）
check_docker() {
    if ! command -v docker >/dev/null 2>&1; then
        error "未找到 docker 命令。请先安装 Docker Desktop 或 OrbStack。"
        exit 1
    fi
    if ! docker info >/dev/null 2>&1; then
        error "Docker 未运行。请先启动 Docker Desktop 或 OrbStack。"
        exit 1
    fi
    info "Docker 已就绪"
}

# 2. 缺少 .env 时从 .env.example 复制
ensure_env() {
    if [ -f .env ]; then
        info ".env 已存在，跳过"
        return
    fi
    if [ ! -f .env.example ]; then
        error "未找到 .env.example，无法生成 .env。"
        exit 1
    fi
    cp .env.example .env
    warn "未找到 .env，已从 .env.example 复制。请按需修改 API Key 等配置。"
}

# 从 .env 读取变量值（环境变量优先级更高，与 docker compose 行为一致）
env_value() {
    local key="$1"
    local default="${2:-}"
    if [ -n "${!key:-}" ]; then
        echo "${!key}"
    elif [ -f .env ]; then
        local val
        val=$(grep -E "^${key}=" .env 2>/dev/null | tail -n1 | cut -d'=' -f2- || true)
        if [ -n "$val" ]; then
            echo "$val"
        else
            echo "$default"
        fi
    else
        echo "$default"
    fi
}

# 3. 启动服务
start_services() {
    info "执行 docker compose up -d --build ..."
    docker compose up -d --build
}

# 4. 等待后端健康检查
wait_for_health() {
    local backend_port
    backend_port=$(env_value BACKEND_PORT 8000)
    local health_url="http://localhost:${backend_port}/health"
    local max_attempts=60
    local attempt=0

    info "等待后端就绪: ${health_url}（最多约 $((max_attempts * 2)) 秒）"
    while [ "$attempt" -lt "$max_attempts" ]; do
        if curl -fsS "$health_url" >/dev/null 2>&1; then
            info "后端已就绪"
            return 0
        fi
        attempt=$((attempt + 1))
        sleep 2
    done

    error "后端在超时时间内未就绪，请查看日志：docker compose logs backend"
    exit 1
}

# 5. 打印访问地址
print_addresses() {
    local frontend_port backend_port
    frontend_port=$(env_value FRONTEND_PORT 5173)
    backend_port=$(env_value BACKEND_PORT 8000)

    echo ""
    info "全部服务已启动！"
    info "前端:       http://localhost:${frontend_port}"
    info "后端:       http://localhost:${backend_port}"
    info "健康检查:   http://localhost:${backend_port}/health"
    info "PostgreSQL: localhost:$(env_value POSTGRES_PORT 5432)"
    echo ""
}

main() {
    check_docker
    ensure_env
    start_services
    wait_for_health
    print_addresses
}

main "$@"
