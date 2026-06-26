# 销售 AI 陪练 · 后端镜像（FastAPI + uvicorn）
FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 系统依赖：ffmpeg 用于把浏览器录制的 webm/opus 转码为 wav 再送 ASR
# （SiliconFlow 等转写服务端解码库不支持 webm 容器，直发会 500）
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 先装依赖以利用构建层缓存（psycopg[binary]/bcrypt 等均有 wheel，无需系统编译链）
COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# 再拷贝应用代码
COPY . /app

EXPOSE 8000

# 启动：先幂等初始化库（建扩展/建表/默认管理员），再起服务
# 生产可按需追加 --workers N（各 worker 内置 provider 单例相互独立）
CMD ["sh", "-c", "python -m app.db.init_db && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
