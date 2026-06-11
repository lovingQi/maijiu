#!/usr/bin/env bash
# 销售 AI 陪练 · 一键部署脚本（核心路径）
# 流程：环境自检 → 准备 .env → 起服务 → 健康等待 → 打印结果
# 适用：本机已有源码 + 联网直连（或已自行配置代理）的标准场景。
# 其他分支见《部署文档》：代理 §3.1 / 域名HTTPS §5.5 / 离线镜像 §5.2 / 备份升级 §7。
set -euo pipefail

# ---------- 基础 ----------
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$PROJECT_ROOT/.env}"
ENV_EXAMPLE="$PROJECT_ROOT/.env.example"
WEB_PORT="${WEB_PORT:-80}"

c_info() { printf '\033[0;32m[INFO]\033[0m %s\n' "$*"; }
c_warn() { printf '\033[0;33m[WARN]\033[0m %s\n' "$*"; }
c_err()  { printf '\033[0;31m[ERR ]\033[0m %s\n' "$*" >&2; }

# ---------- 1. 环境自检 ----------
check_prereq() {
  c_info "检查 Docker 环境..."
  if ! command -v docker >/dev/null 2>&1; then
    c_err "未检测到 docker，请先安装 Docker Engine（见《部署文档》§5.1）"; exit 1
  fi
  if ! docker compose version >/dev/null 2>&1; then
    c_err "未检测到 docker compose v2，请安装 Compose 插件（见《部署文档》§5.1）"; exit 1
  fi
  if ! docker info >/dev/null 2>&1; then
    c_err "无法连接 Docker 守护进程，请确认 Docker 已启动且当前用户有权限"; exit 1
  fi
  c_info "Docker 环境就绪。"
}

# ---------- 2. 准备 .env ----------
# 幂等写键：存在则替换该行，不存在则追加；用 printf 原样写值（兼容含特殊字符的口令/密钥）
set_env_kv() {
  local key="$1" val="$2" tmp
  tmp="$(mktemp)"
  if [ -f "$ENV_FILE" ]; then
    grep -v "^${key}=" "$ENV_FILE" > "$tmp" || true
  fi
  printf '%s=%s\n' "$key" "$val" >> "$tmp"
  mv "$tmp" "$ENV_FILE"
}

get_env_kv() {
  local key="$1"
  [ -f "$ENV_FILE" ] || return 0
  # tr -d '\r'：兼容 CRLF 行尾，避免取到的值尾部带 \r 影响比较
  grep "^${key}=" "$ENV_FILE" | tail -n1 | cut -d= -f2- | tr -d '\r'
}

gen_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  else
    head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'
  fi
}

prepare_env() {
  if [ ! -f "$ENV_FILE" ]; then
    c_info "未发现 .env，从 .env.example 生成..."
    cp "$ENV_EXAMPLE" "$ENV_FILE"
  else
    c_info "已存在 .env，将保留已有配置（含已填 Key），仅补全关键项。"
  fi
  # 规范化行尾为 LF（.env.example 可能为 CRLF），避免值尾带 \r 影响比较与 docker env_file
  sed -i 's/\r$//' "$ENV_FILE"

  # 生产模式
  local ans
  read -r -p "设为生产模式 APP_ENV=prod？[Y/n] " ans || true
  case "${ans:-Y}" in
    [nN]*) c_warn "保持当前 APP_ENV";;
    *) set_env_kv APP_ENV prod; c_info "APP_ENV=prod";;
  esac

  # JWT_SECRET：占位或空则生成，否则保留
  local cur_secret
  cur_secret="$(get_env_kv JWT_SECRET)"
  if [ -z "$cur_secret" ] || [ "$cur_secret" = "change-me-in-prod-please-use-32+chars" ]; then
    set_env_kv JWT_SECRET "$(gen_secret)"
    c_info "已生成随机 JWT_SECRET"
  else
    c_info "JWT_SECRET 已设置，保留不变"
  fi

  # 管理员初始口令
  local pw pw2
  read -r -s -p "设置管理员初始口令（留空则保留现值）: " pw || true; echo
  if [ -n "$pw" ]; then
    read -r -s -p "再次确认口令: " pw2 || true; echo
    if [ "$pw" = "$pw2" ]; then
      set_env_kv AUTH_DEFAULT_ADMIN_PASSWORD "$pw"
      c_info "管理员口令已更新"
    else
      c_warn "两次口令不一致，跳过修改（保留现值）"
    fi
  else
    local curpw; curpw="$(get_env_kv AUTH_DEFAULT_ADMIN_PASSWORD)"
    if [ "$curpw" = "admin123" ]; then
      c_warn "管理员口令仍为默认 admin123，请登录后尽快在系统内修改！"
    fi
  fi

  # 对外 Web 端口
  local port
  read -r -p "对外 Web 端口 [80]: " port || true
  port="${port:-80}"
  WEB_PORT="$port"
  if [ "$port" != "80" ]; then
    set_env_kv WEB_PORT "$port"
  fi
  c_info "Web 端口：$WEB_PORT"
}

# ---------- 3. 起服务 ----------
start_stack() {
  c_info "构建并启动容器（首次较慢）..."
  if ! docker compose up -d --build; then
    c_warn "默认构建失败，回退传统构建器重试..."
    DOCKER_BUILDKIT=0 COMPOSE_DOCKER_CLI_BUILD=0 docker compose up -d --build \
      || { c_err "启动失败，请查看： docker compose logs"; exit 1; }
  fi
}

# ---------- 4. 健康等待 ----------
wait_healthy() {
  c_info "等待服务就绪（最多约 3 分钟）..."
  local i body
  for i in $(seq 1 60); do
    body="$(curl -fsS "http://127.0.0.1:${WEB_PORT}/api/health/ready" 2>/dev/null || true)"
    if printf '%s' "$body" | grep -q '"database":true' \
       && printf '%s' "$body" | grep -q '"redis":true'; then
      c_info "服务就绪。"
      return 0
    fi
    sleep 3
  done
  c_warn "健康检查超时，请排查： docker compose logs -f backend"
  return 0
}

# ---------- 5. 结果 ----------
print_summary() {
  local ip admin
  ip="$(hostname -I 2>/dev/null | awk '{print $1}')"; ip="${ip:-localhost}"
  admin="$(get_env_kv AUTH_DEFAULT_ADMIN_USERNAME)"; admin="${admin:-admin}"
  echo
  c_info "部署完成。"
  echo "  访问地址 : http://${ip}:${WEB_PORT}"
  echo "  管理员   : ${admin}（口令为你刚设置/现有值）"
  echo "  下一步   : 登录后立即改密；进入「管理后台 → 密钥管理」填入各 AI 服务 Key（见部署文档 §5.8）"
  echo "  其他场景 : 代理 §3.1 / 域名HTTPS §5.5 / 离线 §5.2 / 备份升级 §7"
}

main() {
  c_info "===== 销售 AI 陪练 · 一键部署 ====="
  cd "$PROJECT_ROOT"
  check_prereq
  prepare_env
  start_stack
  wait_healthy
  print_summary
}

# 直接执行才跑 main；被 source 时仅加载函数（便于测试）
if [ "${BASH_SOURCE[0]}" = "${0}" ]; then
  main "$@"
fi
