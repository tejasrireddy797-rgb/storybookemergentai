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

JOBS = {
    "occasions/family-milestone": "Three generations of a family walking together in a sunny autumn park, grandparents holding a little girl's hands, leaves drifting down, everyone laughing warmly.",
    "occasions/celebration": "A joyful garden party celebration: a family around a wooden table with a cake, bunting and paper lanterns strung between trees, confetti petals in the air, golden light.",
    "occasions/thank-you": "A little girl handing a handmade card and a small bouquet of wildflowers to her smiling grandmother on a cozy porch, warm afternoon light, heartfelt mood.",
    "occasions/new-baby": "New parents gently holding a swaddled newborn baby in a soft-lit nursery, a rocking chair and a small teddy bear nearby, tender and peaceful mood.",
    "occasions/other": "A cozy reading corner with an open glowing storybook on a wooden bench, a cat curled beside it, plants and warm lamplight, inviting and magical mood.",
    "styles/elegant-portrait": "Elegant family portrait illustration, refined painterly realism with soft brushstrokes, muted sophisticated palette, heirloom keepsake feel. Scene: a little girl in a yellow dress reading a giant glowing storybook under an old oak tree, woodland animals gathered around listening, golden afternoon light. Absolutely no text, letters, or words in the image.",
}

for path, scene in JOBS.items():
    if path.startswith("styles/"):
        prompt = f"Generate an image: {scene}"
    else:
        prompt = f"Generate an image: {STYLE} Scene: {scene}"
    for attempt in (1, 2):
        try:
            r = client.chat.completions.create(
                model="vertex_ai/gemini-2.5-flash-image",
                messages=[{"role": "user", "content": prompt}],
            )
            images = r.choices[0].message.images or []
            url = images[0]["image_url"]["url"]
            img = base64.b64decode(url.split(",", 1)[1])
            with open(f"/app/frontend/public/{path}.png", "wb") as f:
                f.write(img)
            print(path, "saved", len(img), "bytes")
            break
        except Exception as e:
            print(path, f"attempt {attempt} FAILED:", str(e)[:150])
