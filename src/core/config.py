from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration management using pydantic-settings.

    Loads values from environment variables and an optional .env file.
    Validates that required external API keys are provided.
    """

    # Required API Keys
    GEMINI_API_KEY: str = Field(
        ..., description="API key for Gemini LLM (required when LLM_PROVIDER='gemini')."
    )
    DEEPGRAM_API_KEY: str = Field(
        ..., description="API key for Deepgram streaming Speech-to-Text."
    )
    SARVAM_API_KEY: str = Field(
        ..., description="API key for Sarvam AI Text-to-Speech."
    )
    GROQ_API_KEY: str = Field(
        default="",
        description="API key for Groq Cloud (required when LLM_PROVIDER='groq').",
    )

    # Server & Application Configs with defaults
    LOG_LEVEL: str = Field(default="INFO", description="Standard Python logging level.")
    DEBUG: bool = Field(
        default=False, description="Enable debug mode and verbose logging."
    )
    HOST: str = Field(default="0.0.0.0", description="FastAPI host binding address.")
    PORT: int = Field(default=8000, description="FastAPI port binding.")
    LLM_PROVIDER: str = Field(
        default="gemini",
        description="LLM provider to use: 'gemini' or 'groq'.",
    )
    MODEL_NAME: str = Field(
        default="gemini-2.5-flash",
        description="Model name for the selected LLM provider.",
    )

    # Sarvam AI TTS Configuration
    SARVAM_MODEL: str = Field(
        default="bulbul:v3", description="Model name for Sarvam AI TTS."
    )
    SARVAM_SPEAKER: str = Field(
        default="ritu", description="Speaker voice for Sarvam AI TTS."
    )
    SARVAM_SAMPLE_RATE: int = Field(
        default=16000, description="Audio sample rate (Hz) for Sarvam AI TTS."
    )

    # Deepgram STT Configuration
    DEEPGRAM_MODEL: str = Field(
        default="flux-general-en", description="Model name for Deepgram STT."
    )
    DEEPGRAM_ENCODING: str = Field(
        default="linear16", description="Audio encoding for Deepgram STT."
    )
    DEEPGRAM_SAMPLE_RATE: int = Field(
        default=16000, description="Audio sample rate (Hz) for Deepgram STT."
    )
    DEEPGRAM_EOT_THRESHOLD: int = Field(
        default=1000,
        description="End of turn timeout (ms) for Deepgram STT (minimum 1000ms).",
    )

    # Configuration for loading from env files
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Singleton Settings instance
try:
    settings = Settings()
except Exception:
    # If environment variables are missing during startup/import,
    # pydantic will raise a ValidationError.
    raise
