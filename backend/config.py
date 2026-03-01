"""
Omni-SRE Configuration — loads from .env
"""
import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    # Mistral AI
    mistral_api_key: str = os.getenv("MISTRAL_API_KEY", "")

    # Mem0
    mem0_api_key: str = os.getenv("MEM0_API_KEY", "")

    # ElevenLabs (optional)
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")

    # Neo4j (optional)
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "")

    # App
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    debug: bool = os.getenv("DEBUG", "true").lower() == "true"

    class Config:
        env_file = ".env"


settings = Settings()
