import base64
import os
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
from openai import OpenAI

client = OpenAI(api_key=os.environ["EMERGENT_LLM_KEY"], base_url="https://integrations.emergentagent.com/llm/v1")

SCENE = (
    "Scene: a little girl in a yellow dress reading a giant glowing storybook under an old oak tree, "
    "with woodland animals gathered around listening, golden afternoon light."
)
RULES = (
    " Wholesome, non-religious everyday imagery (except the Bible-Inspired Fresco style), "
    "absolutely no text, letters, or words in the image."
)

STYLES = {
    "soft-watercolor": "Soft hand-painted watercolor children's picture-book illustration, gentle earthy palette of cream, sage and terracotta, visible paper texture, soft edges.",
    "classic-storybook": "Classic vintage storybook illustration, detailed ink outlines with rich painted color, golden-age picture-book charm like classic fairy tale books.",
    "gentle-cartoon": "Gentle modern cartoon illustration for children, rounded friendly shapes, bright soft colors, clean simple backgrounds, playful and warm.",
    "bible-fresco": "Bible-inspired fresco illustration, reverent Renaissance mural style, warm ochre and deep blue tones, soft divine light, timeless and gentle.",
    "elegant-portrait": "Elegant family portrait illustration, refined painterly realism with soft brushstrokes, muted sophisticated palette, heirloom keepsake feel.",
}

os.makedirs("/app/frontend/public/styles", exist_ok=True)

for slug, style in STYLES.items():
    prompt = f"Generate an image: {style}{RULES} {SCENE}"
    try:
        r = client.chat.completions.create(
            model="vertex_ai/gemini-2.5-flash-image",
            messages=[{"role": "user", "content": prompt}],
        )
        images = r.choices[0].message.images or []
        url = images[0]["image_url"]["url"]
        img = base64.b64decode(url.split(",", 1)[1])
        with open(f"/app/frontend/public/styles/{slug}.png", "wb") as f:
            f.write(img)
        print(slug, "saved", len(img), "bytes")
    except Exception as e:
        print(slug, "FAILED:", str(e)[:200])
