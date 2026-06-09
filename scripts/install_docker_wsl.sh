#!/usr/bin/env bash
# 在 WSL2 Ubuntu 22.04 上安装 Docker Engine + Compose 插件（国内镜像加速）。
# 用法： sudo bash scripts/install_docker_wsl.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "请用 sudo 运行： sudo bash scripts/install_docker_wsl.sh" >&2
  exit 1
fi

REAL_USER="${SUDO_USER:-$USER}"
ARCH="$(dpkg --print-architecture)"
CODENAME="$(. /etc/os-release && echo "$VERSION_CODENAME")"
# 国内镜像（中科大 USTC，已验证可达）；如需可改为 https://mirrors.aliyun.com/docker-ce 或官方 https://download.docker.com
DOCKER_MIRROR="https://mirrors.ustc.edu.cn/docker-ce"
# 给 apt 加超时与重试上限，避免无关第三方源（如 gazebo）长时间卡住
APT_OPTS="-o Acquire::Retries=1 -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15"

echo ">>> [1/5] 安装依赖与 Docker GPG 公钥"
apt-get $APT_OPTS update -y || true
apt-get install -y ca-certificates curl gnupg
install -m 0755 -d /etc/apt/keyrings
rm -f /etc/apt/keyrings/docker.gpg
curl -fsSL --connect-timeout 20 --retry 2 "${DOCKER_MIRROR}/linux/ubuntu/gpg" -o /tmp/docker.gpg.asc
gpg --batch --yes --dearmor -o /etc/apt/keyrings/docker.gpg /tmp/docker.gpg.asc
rm -f /tmp/docker.gpg.asc
chmod a+r /etc/apt/keyrings/docker.gpg

echo ">>> [2/5] 配置 apt 源"
echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] ${DOCKER_MIRROR}/linux/ubuntu ${CODENAME} stable" \
  > /etc/apt/sources.list.d/docker.list

echo ">>> [3/5] 安装 Docker Engine + Compose 插件"
apt-get $APT_OPTS update -y || true
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

echo ">>> [4/5] 配置镜像加速并启动 docker（WSL2 已启用 systemd）"
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://dockerproxy.com",
    "https://mirror.baidubce.com"
  ]
}
JSON
systemctl enable --now docker
usermod -aG docker "${REAL_USER}"

echo ">>> [5/5] 验证版本"
docker version
docker compose version

echo
echo "✅ Docker 安装完成。"
echo "提示：把用户加入 docker 组需【重开 WSL 终端】后生效（或执行 newgrp docker）。"
echo "下一步启动项目依赖（在 ~/project1）： sudo docker compose up -d"
