from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ProofPilot AI"
    app_tagline: str = "Every Claim Deserves Proof."
    app_env: str = "local"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # AI provider: "vertex" / "vertex_gemini" (Vertex AI + ADC) or "local" (deterministic offline fallback)
    ai_provider: str = "vertex"
    google_cloud_project: str = "proofpilot-ai-518910"
    google_cloud_location: str = "global"
    gemini_model: str = "gemini-3.8-flash"

    # Safety & credit protection controls
    ai_fallback_to_local: bool = True
    vertex_enable_on_seed: bool = False
    vertex_timeout_seconds: float = 30.0
    vertex_max_output_tokens: int = 1024
    vertex_temperature: float = 0.1

    seed_dir: Path = BASE_DIR / "data" / "seed"
    state_dir: Path = BASE_DIR / "data" / "state"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
