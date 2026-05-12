"""集中读取环境变量与运行时配置。

- 三个真实模块（resume_parse / job_rag / resume_optimizer）原本读取的
  环境变量都保持不动（直接透传给 os.environ），保证模块行为与原仓库一致。
- 本文件只额外暴露编排层自身需要的配置（端口、CORS、日志级别等）。
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """编排层配置（仅编排层使用，不与三模块的 env 重复）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="JOBPILOT_",
    )

    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    # 允许跨域来源；逗号分隔。默认 * 适合本地 Demo。
    cors_origins: str = "*"

    # 文件上传暂存
    upload_max_files: int = 64
    upload_max_size_mb: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [s.strip() for s in self.cors_origins.split(",") if s.strip()]


settings = Settings()
