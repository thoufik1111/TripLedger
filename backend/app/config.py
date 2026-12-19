import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    spreadsheet_id: str = os.getenv("SPREADSHEET_ID", "")
    credentials_file: str = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service-account.json")
    credentials_json: str = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    sync_interval: int = int(os.getenv("SYNC_INTERVAL_SECONDS", "15"))
    cors_origins: list = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))


settings = Settings()
