import os
from pathlib import Path
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import certifi

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# Get MongoDB URI and add SSL certificate if needed
mongo_uri = os.environ.get("MONGODB_URI", os.environ.get("MONGO_URL", "mongodb://localhost:27017"))

# Ensure SSL is enabled and certificate is verified
if "mongodb+srv://" in mongo_uri:
    # Add SSL certificate verification for MongoDB Atlas
    if "?" in mongo_uri:
        mongo_uri += f"&tlsCAFile={certifi.where()}"
    else:
        mongo_uri += f"?tlsCAFile={certifi.where()}"

client = AsyncIOMotorClient(mongo_uri, serverSelectionTimeoutMS=10000)
db = client[os.environ.get("DB_NAME", "storieswewrote")]
