from sqlalchemy import create_engine
from app.core.config import settings

url = (
    f"mysql+pymysql://{settings.kodi_db_user}:{settings.kodi_db_password}"
    f"@{settings.kodi_db_host}:{settings.kodi_db_port}/{settings.kodi_db_name}"
    "?charset=utf8mb4"
)
kodi_engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800, future=True)
