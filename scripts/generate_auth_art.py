import asyncio
import base64
import os
import requests
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")

PROMPT = (
    "A whimsical watercolor children's storybook illustration, painterly style like a classic "
    "picture book. A magical cozy corner: a large open storybook resting on a soft cream blanket "
    "inside a little wooden reading nook with an arched window, its glowing pages lifting a trail "
    "of golden sparkles, stars, paper boats and tiny floating castles up into a dreamy night-blue sky. "
    "A steaming mug, a small lantern and stacked picture books nearby. Soft earthy palette of cream, "
    "sage green, warm sand and dusk blue. Loose watercolor brushstrokes, visible paper texture, "
    "dreamy and nostalgic. No people, no children, no animals, no creatures anywhere in the scene. "
    "Absolutely no text, letters or words in the image. Portrait orientation."
)

def main():
    key = os.environ["OPENAI_API_KEY"]
    res = requests.post(
        "https://integrations.emergentagent.com/llm/images/generations",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": "gpt-image-2", "prompt": PROMPT, "n": 1, "size": "1024x1536"},
        timeout=180,
    )
    res.raise_for_status()
    item = res.json()["data"][0]
    if item.get("b64_json"):
        img = base64.b64decode(item["b64_json"])
    else:
        img = requests.get(item["url"], timeout=60).content
    with open("/app/frontend/public/auth-illustration.jpg", "wb") as f:
        f.write(img)
    print("saved", len(img), "bytes")

main()
