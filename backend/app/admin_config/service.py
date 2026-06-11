"""在线密钥管理服务（仅 admin）。

仅管理外部 AI 服务凭证（LLM/Embedding/Rerank/ASR/TTS）：
- 读取：反映当前生效值（os.environ 优先）。
- 写回：用 python-dotenv set_key 写回宿主 .env（容器内经卷挂载到 /.env），并即时重载。
- 即时生效：更新 os.environ + settings 实例字段 + 重置各 provider 单例，无需重启。
- 测试连接：用临时实例对各服务探活（ASR 仅做可达性校验）。
"""
from __future__ import annotations

import os
from pathlib import Path

from app.core import config as _config
from app.core.config import get_settings
from app.core.logging import logger

# 服务分组 -> .env 变量名；kind 决定探活方式
ENV_GROUPS: list[dict] = [
    {"service": "llm_primary", "kind": "chat", "key": "LLM_PRIMARY_API_KEY", "url": "LLM_PRIMARY_BASE_URL", "model": "LLM_PRIMARY_MODEL"},
    {"service": "llm_fallback", "kind": "chat", "key": "LLM_FALLBACK_API_KEY", "url": "LLM_FALLBACK_BASE_URL", "model": "LLM_FALLBACK_MODEL"},
    {"service": "llm_catalog", "kind": "chat", "key": "LLM_CATALOG_API_KEY", "url": "LLM_CATALOG_BASE_URL", "model": "LLM_CATALOG"},
    {"service": "llm_official", "kind": "chat", "key": "LLM_API_KEY", "url": "LLM_BASE_URL", "model": "LLM_CHAT_MODEL"},
    {"service": "embedding", "kind": "embedding", "key": "EMBEDDING_API_KEY", "url": "EMBEDDING_BASE_URL", "model": "EMBEDDING_MODEL"},
    {"service": "rerank", "kind": "rerank", "key": "RERANK_API_KEY", "url": "RERANK_BASE_URL", "model": "RERANK_MODEL"},
    {"service": "asr", "kind": "asr", "key": "ASR_API_KEY", "url": "ASR_BASE_URL", "model": "ASR_MODEL"},
    {"service": "tts", "kind": "tts", "key": "TTS_API_KEY", "url": "TTS_BASE_URL", "model": "TTS_MODEL"},
]

_BY_SERVICE = {g["service"]: g for g in ENV_GROUPS}

# 写回 settings 实例的字段映射（embedding/rerank 经 settings 读取，需同步）
_SETTINGS_ATTR = {
    "EMBEDDING_API_KEY": "embedding_api_key",
    "EMBEDDING_BASE_URL": "embedding_base_url",
    "EMBEDDING_MODEL": "embedding_model",
    "RERANK_API_KEY": "rerank_api_key",
    "RERANK_BASE_URL": "rerank_base_url",
    "RERANK_MODEL": "rerank_model",
}


def _env_path() -> Path:
    """与 config.py 一致的 .env 解析路径（容器内为 /.env，本地为项目根 .env）。"""
    return Path(_config.__file__).resolve().parents[3] / ".env"


def _set_env_vars(path: str, updates: dict[str, str]) -> None:
    """原地更新 .env 中的变量（已存在则替换，否则追加），不使用临时文件 + rename。

    适配单文件 bind-mount（容器内 /.env）场景：os.replace 重命名到挂载点会报
    EBUSY，故直接覆盖写回原文件以保留挂载 inode。值不加引号（与原 quote_mode=never 一致）。
    """
    if not updates:
        return
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    remaining = dict(updates)
    out: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key in remaining:
                out.append(f"{key}={remaining.pop(key)}")
                continue
        out.append(line)
    for key, val in remaining.items():
        out.append(f"{key}={val}")
    p.write_text("\n".join(out) + "\n", encoding="utf-8")


def _first_model(model_field: str) -> str:
    """兼容 catalog 列表 'id|name|think,...'，取第一个模型 id。"""
    first = (model_field or "").split(",")[0].strip()
    return first.split("|")[0].strip()


def read_keys() -> list[dict]:
    """读取各服务当前生效的凭证（明文）。"""
    items = []
    for g in ENV_GROUPS:
        items.append(
            {
                "service": g["service"],
                "key": os.getenv(g["key"], ""),
                "base_url": os.getenv(g["url"], ""),
                "model": os.getenv(g["model"], ""),
            }
        )
    return items


def write_keys(items: list[dict]) -> None:
    """写回 .env 并即时重载。仅处理已知服务、非 None 字段。"""
    path = str(_env_path())
    applied: dict[str, str] = {}
    for it in items:
        svc = it.get("service")
        g = _BY_SERVICE.get(svc)
        if not g:
            continue
        for field, env in (("key", g["key"]), ("base_url", g["url"]), ("model", g["model"])):
            # 模型菜单（LLM_CATALOG）改由 /admin/catalog 专管，避免与本接口双写互相覆盖
            if svc == "llm_catalog" and field == "model":
                continue
            if it.get(field) is not None:
                applied[env] = str(it[field])
    _set_env_vars(path, applied)
    reload_ai_config(applied)
    logger.info("已更新在线密钥配置：%s", ",".join(sorted(applied.keys())) or "(空)")


def read_catalog() -> dict:
    """读取可选模型菜单：返回 {items: [{id, think}], default}。

    仅解析 LLM_CATALOG 共享菜单串；官方 DeepSeek 等独立项不在此管理。
    default 取当前主力模型 LLM_PRIMARY_MODEL。
    """
    raw = os.getenv("LLM_CATALOG", "")
    items: list[dict] = []
    seen: set[str] = set()
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = [p.strip() for p in entry.split("|")]
        mid = parts[0] if parts else ""
        if not mid or mid in seen:
            continue
        seen.add(mid)
        think = len(parts) > 2 and parts[2].lower() == "think"
        items.append({"id": mid, "think": think})
    return {"items": items, "default": os.getenv("LLM_PRIMARY_MODEL", "")}


def write_catalog(items: list[dict], default: str | None = None) -> None:
    """写回模型菜单（LLM_CATALOG）并即时生效；可选同步默认主力（LLM_PRIMARY_MODEL）。

    - 条目格式：think 模型拼 'id||think'，非 think 拼 'id'（显示名留空，下拉直接显示 id）。
    - default 非空时写回 LLM_PRIMARY_MODEL（网关对 model=None 的调用会回退到该默认模型）。
    """
    path = str(_env_path())
    entries: list[str] = []
    seen: set[str] = set()
    for it in items:
        mid = str(it.get("id") or "").strip()
        if not mid or mid in seen:
            continue
        seen.add(mid)
        entries.append(f"{mid}||think" if it.get("think") else mid)
    catalog_str = ",".join(entries)
    applied: dict[str, str] = {"LLM_CATALOG": catalog_str}
    if default is not None and str(default).strip():
        applied["LLM_PRIMARY_MODEL"] = str(default).strip()
    _set_env_vars(path, applied)
    reload_ai_config(applied)
    logger.info("已更新模型菜单 LLM_CATALOG（%d 项）默认=%s", len(entries), applied.get("LLM_PRIMARY_MODEL", "未改"))


def reload_ai_config(applied: dict[str, str]) -> None:
    """即时生效：更新 os.environ + settings 字段 + 重置各 provider 单例。"""
    for env, val in applied.items():
        os.environ[env] = val
    s = get_settings()
    for env, attr in _SETTINGS_ATTR.items():
        if env in applied:
            setattr(s, attr, applied[env])
    # 重置所有 AI 单例，下次调用按最新配置重建
    from app.model_gateway.gateway import reset_gateway
    from app.retrieval.embeddings import reset_embedding_provider
    from app.retrieval.rerank import reset_reranker
    from app.voice.asr import reset_asr_provider
    from app.voice.tts import reset_tts_provider

    reset_gateway()
    reset_embedding_provider()
    reset_reranker()
    reset_asr_provider()
    reset_tts_provider()


def test_connection(service: str, key: str, base_url: str, model: str) -> tuple[bool, str]:
    """对单个服务探活；ASR 仅做端点可达性校验。"""
    g = _BY_SERVICE.get(service)
    if not g:
        return False, "未知服务"
    if not key or not base_url:
        return False, "缺少 key 或 base_url"
    kind = g["kind"]
    try:
        if kind == "chat":
            from app.model_gateway.providers import HTTPLLMProvider
            from app.model_gateway.schemas import ChatMessage

            m = _first_model(model) if service == "llm_catalog" else model
            if not m:
                return False, "缺少 model"
            HTTPLLMProvider("test", key, base_url, m).chat(
                [ChatMessage(role="user", content="ping")], max_tokens=1
            )
            return True, "ok"
        if kind == "embedding":
            from app.retrieval.embeddings import HTTPEmbeddingProvider

            HTTPEmbeddingProvider(key, base_url, model or "", 1024).embed(["ping"])
            return True, "ok"
        if kind == "rerank":
            from app.retrieval.rerank import HTTPReranker

            HTTPReranker(key, base_url, model or "").rerank("ping", [(0, "ping")], 1)
            return True, "ok"
        if kind == "tts":
            import httpx

            from app.voice.voices import resolve_voice

            resp = httpx.post(
                f"{base_url.rstrip('/')}/audio/speech",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model or "",
                    "input": "测试",
                    "voice": resolve_voice(None),
                    "response_format": "wav",
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return (len(resp.content) > 0), ("ok" if resp.content else "无音频返回")
        if kind == "asr":
            import httpx

            resp = httpx.get(
                base_url, headers={"Authorization": f"Bearer {key}"}, timeout=15.0
            )
            if resp.status_code in (401, 403):
                return False, f"鉴权失败（HTTP {resp.status_code}）"
            return True, f"可达（HTTP {resp.status_code}）"
        return False, "未知探活类型"
    except Exception as e:  # noqa: BLE001 - 探活失败返回原因，不抛出
        return False, str(e)
