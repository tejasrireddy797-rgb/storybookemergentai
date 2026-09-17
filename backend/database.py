import os
from pathlib import Path
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import certifi

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_uri = os.environ.get("MONGODB_URI", os.environ.get("MONGO_URL", "mongodb://localhost:27017"))

client = AsyncIOMotorClient(
    mongo_uri,
    serverSelectionTimeoutMS=10000,
    tlsCAFile=certifi.where(),
)
db = client[os.environ.get("DB_NAME", "storieswewrote")]
