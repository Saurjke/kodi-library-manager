from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    kodi_db_host: str = ""
    kodi_db_port: str = "3306"
    kodi_db_name: str = "MyVideos150"
    kodi_db_user: str = ""
    kodi_db_password: str = ""
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    sqlite_database: str = "/app/storage/sqlite/klm.db"
    klm_wikidata_enabled: bool = True

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore"
    )
@lru_cache
def get_settings():
    return Settings()

settings = get_settings()
