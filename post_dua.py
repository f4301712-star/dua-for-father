import os, json, hashlib, datetime, requests
from pathlib import Path
from zoneinfo import ZoneInfo

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
AMPOST_KEY = os.environ["AMPOST_API_KEY"]
ARCHIVE = Path("duas.json")
TZ = ZoneInfo("Asia/Riyadh")

def load_archive():
    if ARCHIVE.exists():
        try:
            return json.loads(ARCHIVE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []

def generate_dua(previous):
    recent = "\n".join("- " + x["text"] for x in previous[-100:])
    prompt = f"""اكتب دعاءً عربيًا مؤثرًا وقصيرًا مناسبًا كتغريدة على X (بحد أقصى 240 حرفًا).
الموضوع: الدعاء للوالد المتوفى، وأحيانًا الدعاء العام لجميع موتى المسلمين، لكن اجعل أغلب الأدعية بصيغة الدعاء لأبي.
شروط مهمة:
- أنشئ دعاءً أصليًا جديدًا، لا تعِد صياغة الأدعية السابقة ولا تكرر فكرتها أو بدايتها.
- لا تنسب نصًا إلى القرآن أو السنة، ولا تخترع حديثًا أو وعدًا دينيًا.
- دون روابط أو هاشتاقات أو مقدمات أو علامات اقتباس.
- صياغة عربية سليمة، رقيقة وصادقة، بلا مبالغة غير شرعية.
- أخرج نص الدعاء فقط.
أدعية منشورة سابقًا، تجنب تشابهها في اللفظ والفكرة:
{recent}
"""
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    r = requests.post(url, params={"key": GEMINI_KEY},
        json={"contents":[{"parts":[{"text":prompt}]}],
              "generationConfig":{"temperature":0.9,"maxOutputTokens":180}}, timeout=60)
    r.raise_for_status()
    data = r.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip().strip('"')
    if not text or len(text) > 280:
        raise ValueError("Generated text is empty or too long")
    return text

def post_to_x(text):
    url = "https://api.ampost.io/api/posts"
    r = requests.post(url, headers={
        "Authorization": f"Bearer {AMPOST_KEY}",
        "Content-Type": "application/json"
    }, json={"platforms":["twitter"],"text":text,"publishNow":True}, timeout=60)
    r.raise_for_status()
    return r.json()

def main():
    now = datetime.datetime.now(TZ)
    # Publish on odd calendar dates: approximately 15 posts per month,
    # staying within Ampost Free's 15 X posts / 30 days limit.
    if now.day % 2 == 0:
        print(f"Skipping {now.date()}: every-other-day free schedule.")
        return
    archive = load_archive()
    text = generate_dua(archive)
    normalized = " ".join(text.split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    if any(x.get("hash") == digest for x in archive):
        raise RuntimeError("Exact duplicate detected; refusing to publish.")
    result = post_to_x(text)
    archive.append({"date":now.isoformat(),"text":text,"hash":digest,"result":result})
    ARCHIVE.write_text(json.dumps(archive,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Published:", text)

if __name__ == "__main__":
    main()
