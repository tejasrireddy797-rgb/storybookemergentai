import asyncio
import base64
import os
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")

PROMPT = (
    "Soft watercolor children's storybook illustration, professional picture-book quality. "
    "A warm scene of a young Indian father in a teal shirt and mother in a sage dress reading a large open "
    "storybook with their little daughter, all three sitting cozily on a cream sofa in a sunlit living room. "
    "The little girl points at the book with wonder. Golden afternoon light through a window, potted plant, "
    "a few floating autumn leaves in the air. Gentle earthy palette of cream, sage green, terracotta and gold. "
    "Painterly watercolor texture, soft edges, heartwarming and wholesome. "
    "Ordinary non-religious everyday imagery only: no crosses, no churches, no religious symbols. "
    "Absolutely no text, letters, or words in the image."
)

async def main():
    from litellm import aimage_generation
    res = await aimage_generation(
        model="vertex_ai/gemini-3-pro-image-preview",
        prompt=PROMPT,
        n=1,
        api_key=os.environ["EMERGENT_LLM_KEY"],
        api_base="https://integrations.emergentagent.com/llm",
    )
    item = res.data[0]
    b64 = item.get("b64_json") if isinstance(item, dict) else getattr(item, "b64_json", None)
    if not b64:
        url = item.get("url") if isinstance(item, dict) else getattr(item, "url", None)
        import requests
        img = requests.get(url, timeout=60).content
    else:
        img = base64.b64decode(b64)
    with open("/app/frontend/public/hero-storybook.png", "wb") as f:
        f.write(img)
    print("saved", len(img), "bytes")

asyncio.run(main())
