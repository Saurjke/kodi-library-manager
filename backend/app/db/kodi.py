from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from app.core.config import settings

url = URL.create(
    'mysql+pymysql',
    username=settings.kodi_db_user,
    password=settings.kodi_db_password,
    host=settings.kodi_db_host,
    port=settings.kodi_db_port,
    database=settings.kodi_db_name,
    query={'charset': 'utf8mb4'},
)
kodi_engine = create_engine(
    url, pool_pre_ping=True, pool_recycle=1800, future=True,
    connect_args={"connect_timeout": 5, "read_timeout": 60},
)
