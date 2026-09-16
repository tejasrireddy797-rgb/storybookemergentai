import os
from pathlib import Path
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

client = AsyncIOMotorClient(os.environ.get("MONGO_URL") or os.environ.get("MONGODB_URI"))
db = client[os.environ.get("DB_NAME", "test_database")]
