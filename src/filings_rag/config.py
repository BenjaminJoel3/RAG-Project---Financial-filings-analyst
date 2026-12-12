"""Settings loaded from environment variables or a local .env file."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# v1 coverage: about 20 large US companies in three sectors (see docs/spec.md).
DEFAULT_TICKERS: tuple[str, ...] = (
    # Technology
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "NVDA",
    "META",
    "ORCL",
    # Banks
    "JPM",
    "BAC",
    "WFC",
    "C",
    "GS",
    "MS",
    # Retail
    "WMT",
    "COST",
    "TGT",
    "HD",
    "LOW",
    "KR",
    "DG",
)
DEFAULT_FISCAL_YEARS: tuple[int, ...] = (2021, 2022, 2023, 2024, 2025)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    sec_user_agent: str = Field(
        "",
        description="Identifies this client to the SEC, e.g. 'my-project me@example.com'.",
    )
    data_dir: Path = Path("data")
    sec_max_requests_per_second: float = Field(8.0, le=10.0)

    database_url: str = "postgresql://postgres:postgres@localhost:5432/filings"
    # Read from the environment or .env. Unset falls back to the SDK's own credential
    # lookup (an exported ANTHROPIC_API_KEY or an `ant auth login` profile).
    anthropic_api_key: SecretStr | None = None
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    answer_model: str = "claude-opus-5-5"
    answer_effort: str = "medium"
    judge_model: str = "claude-opus-5-5"
    retrieval_mode: str = Field("hybrid", pattern="^(vector|fulltext|hybrid)$")
    top_k: int = 5

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "edgar_cache"


def make_anthropic_client(settings: Settings):
    """Anthropic client using the key from settings (so a key in .env works)."""
    import anthropic

    if settings.anthropic_api_key and settings.anthropic_api_key.get_secret_value():
        return anthropic.Anthropic(api_key=settings.anthropic_api_key.get_secret_value())
    return anthropic.Anthropic()
