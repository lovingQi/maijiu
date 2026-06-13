"""应用配置：从环境变量 / .env 读取（pydantic-settings）。"""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# 将项目根目录的 .env 注入 os.environ：使 os.getenv 读取的配置（LLM/ASR/TTS）
# 与 pydantic-settings 字段同时生效，且与启动 cwd 无关。
# 测试环境通过 COACH_DISABLE_DOTENV 跳过，以保持占位/默认行为。
if not os.getenv("COACH_DISABLE_DOTENV"):
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 应用
    app_name: str = "sales-ai-coach"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    # 日志：总开关（A2，运行时可在「系统日志」页切换并写回 .env）、文件目录、轮转/保留
    log_enabled: bool = True
    log_dir: str = "logs"
    log_rotation: str = "00:00"  # 按天轮转（每日 0 点切新文件）
    log_retention_days: int = 30  # 日志文件保留天数（loguru 自动清理）
    log_error_retention_days: int = 14  # DB error_log 表保留天数

    # 数据库 / 缓存
    database_url: str = "postgresql+psycopg://coach:coach_pwd@localhost:5432/coach"
    redis_url: str = "redis://localhost:6379/0"

    # 向量维度（与所选 Embedding 模型一致）
    embedding_dim: int = 1024

    # Embedding 服务（OpenAI 兼容；缺省 Key 时回退本地占位实现）
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model: str = ""

    # Rerank 服务（缺省 Key 时回退 passthrough）
    rerank_api_key: str = ""
    rerank_base_url: str = ""
    rerank_model: str = ""

    # 检索参数
    retrieval_top_k: int = 5  # 最终返回数（合同 §3.1 Top-5）
    retrieval_candidate_k: int = 20  # 各路召回候选数
    chunk_max_chars: int = 600  # 切片最大字符数
    chunk_overlap_chars: int = 80  # 切片重叠字符数

    # 开启"思考"时的输出 token 上限（关思考时各应用用各自默认值）
    llm_think_max_tokens: int = 2000

    # 评分：LLM 通道权重（0=纯规则，1=纯LLM；规则分作为客观锚，默认偏规则）
    scoring_llm_weight: float = 0.4

    # Langfuse 可观测（缺省 Key 时全部 no-op，不影响主流程）
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # 鉴权（JWT + RBAC）
    jwt_secret: str = "change-me-in-prod-please-use-32+chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    auth_default_admin_username: str = "admin"
    auth_default_admin_password: str = "admin123"

    # 语音首音延迟目标（秒，合同约定值）
    voice_first_audio_target_seconds: float = 3.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
