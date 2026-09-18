import os
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import certifi

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

 copilot/add-prodigi-print-integration
mongo_uri = os.environ.get("MONGO_URL") or os.environ.get("MONGODB_URI")
if not mongo_uri:
    raise RuntimeError("MONGO_URL or MONGODB_URI must be configured")

db_name = os.environ.get("DB_NAME", "").strip()
if not db_name:
    parsed = urlparse(mongo_uri)
    db_name = parsed.path.lstrip("/").split("?")[0]
if not db_name:
    raise RuntimeError("DB_NAME must be configured or included in MongoDB URI path")

client = AsyncIOMotorClient(mongo_uri)
db = client[db_name]

mongo_uri = os.environ.get("MONGODB_URI", os.environ.get("MONGO_URL", "mongodb://localhost:27017"))

client = AsyncIOMotorClient(
    mongo_uri,
    serverSelectionTimeoutMS=10000,
    tlsCAFile=certifi.where(),
)
db = client[os.environ.get("DB_NAME", "storieswewrote")]
 main
