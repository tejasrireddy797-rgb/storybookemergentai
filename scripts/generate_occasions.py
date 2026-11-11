import base64
import os
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
from openai import OpenAI

client = OpenAI(api_key=os.environ["EMERGENT_LLM_KEY"], base_url="https://integrations.emergentagent.com/llm/v1")

STYLE = (
    "Soft watercolor children's storybook illustration, professional picture-book quality, painterly texture, "
    "soft edges, gentle earthy palette of cream, sage green, terracotta and gold, warm natural light, "
    "wholesome and heartwarming. Ordinary non-religious everyday imagery only: no crosses, no churches, "
    "no religious symbols. Absolutely no text, letters, or words in the image."
)

SCENES = {
    "birthday": (
        "A joyful little girl's birthday scene: a watercolor cake with candles on a wooden table, "
        "the girl in a yellow dress about to blow the candles, soft balloons and bunting in warm colors, "
        "gifts wrapped in kraft paper beside her."
    ),
    "wedding": (
        "A tender wedding anniversary scene: a couple holding hands in a blooming garden, the woman holding "
        "a small bouquet of wildflowers, soft golden-hour light, petals drifting in the air."
    ),
    "graduation": (
        "A proud graduation scene: a smiling young graduate in a dark gown and cap holding a diploma scroll, "
        "family clapping warmly in a sunlit garden, confetti-like flower petals floating in the air."
    ),
}

os.makedirs("/app/frontend/public/occasions", exist_ok=True)

for name, scene in SCENES.items():
    prompt = f"Generate an image: {STYLE} Scene: {scene}"
    try:
        r = client.chat.completions.create(
            model="vertex_ai/gemini-2.5-flash-image",
            messages=[{"role": "user", "content": prompt}],
        )
        images = r.choices[0].message.images or []
        url = images[0]["image_url"]["url"]
        img = base64.b64decode(url.split(",", 1)[1])
        path = f"/app/frontend/public/occasions/{name}.png"
        with open(path, "wb") as f:
            f.write(img)
        print(name, "saved", len(img), "bytes")
    except Exception as e:
        print(name, "FAILED:", str(e)[:200])
