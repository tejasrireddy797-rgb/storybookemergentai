import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ConfigurationError

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_uri = os.environ.get("MONGO_URL") or os.environ.get("MONGODB_URI")

if not mongo_uri:
    class _UnavailableAdmin:
        async def command(self, *_args, **_kwargs):
            raise ConfigurationError("MongoDB is not configured")

    class _UnavailableClient:
        admin = _UnavailableAdmin()

        def close(self):
            return None

    client = _UnavailableClient()
    db = None
    db_name = os.environ.get("DB_NAME", "").strip()
else:
    db_name = os.environ.get("DB_NAME", "").strip()
    if not db_name:
        parsed = urlparse(mongo_uri)
        db_name = parsed.path.lstrip("/").split("?")[0]
    if not db_name:
        raise RuntimeError("DB_NAME must be configured or included in MongoDB URI path")

    client = AsyncIOMotorClient(mongo_uri)
    db = client[db_name]
