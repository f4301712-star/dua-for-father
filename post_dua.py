import os
import json
import hashlib
import datetime
import uuid
import requests
from pathlib import Path
from zoneinfo import ZoneInfo

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
AMPOST_KEY = os.environ["AMPOST_API_KEY"]

ARCHIVE = Path("duas.json")
TZ = ZoneInfo("Asia/Riyadh")


def load_archive():
    if ARCHIVE.exists():
        try:
            return json.loads(
                ARCHIVE.read_text(encoding="utf-8")
            )
        except Exception:
            pass
    return []


def generate_dua(previous):
    recent = "\n".join(
        "- " + x["text"] for x in previous[-100:]
    )

    prompt = f"""
اكتب دعاءً عربيًا مؤثرًا وقصيرًا مناسبًا كتغريدة على X.
الموضوع الأساسي: الدعاء لوالدي المتوفى.

اجعل أغلب الأدعية موجهة لأبي، وأحيانًا
دعاءً عامًا لجميع موتى المسلمين.

الشروط:
- اكتب دعاءً جديدًا أصليًا.
- تجنب تكرار ألفاظ الأدعية السابقة ومعانيها وبداياتها.
- نوّع بين الدعاء بالرحمة والمغفرة والنور
  والسكينة ورفعة الدرجة والجنة.
- لا تنسب كلامًا إلى القرآن أو السنة دون تحقق.
- لا تخترع أحاديث أو وعودًا دينية.
- لا تستخدم هاشتاقات أو روابط أو مقدمات.
- اجعل النص أقل من 240 حرفًا.
- اكتب دعاءً صادقًا ورقيقًا بلغة عربية سليمة.
- أخرج الدعاء فقط.

الأدعية السابقة التي يجب تجنب تشابهها:
{recent}
"""

    url = (
        "https://generativelanguage.googleapis.com/"
        "v1beta/models/gemini-3.5-flash:generateContent"
    )

    response = requests.post(
        url,
        params={"key": GEMINI_KEY},
        json={
            "contents": [
                {"parts": [{"text": prompt}]}
            ],
            "generationConfig": {
                "temperature": 0.9,
                "maxOutputTokens": 180
            }
        },
        timeout=60
    )

    response.raise_for_status()
    data = response.json()

    text = (
        data["candidates"][0]["content"]["parts"][0]["text"]
        .strip()
        .strip('"')
    )

    if not text or len(text) > 280:
        raise ValueError("Generated text is empty or too long")

    return text


def post_to_x(text):
    url = "https://api.ampost.io/api/posts"

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {AMPOST_KEY}",
            "Content-Type": "application/json",
            "Idempotency-Key": str(uuid.uuid4())
        },
        json={
            "targets": [
                {"platforms": ["twitter"]}
            ],
            "text": text,
            "publishNow": True
        },
        timeout=60
    )

    response.raise_for_status()
    return response.json()


def main():
    now = datetime.datetime.now(TZ)

    # نشر يومًا بعد يوم لتقليل استهلاك حد الخطة المجانية
    if now.day % 2 == 0:
        print("Skipping even calendar date:", now.date())
        return

    archive = load_archive()

    text = generate_dua(archive)
    normalized = " ".join(text.split())

    digest = hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()

    if any(x.get("hash") == digest for x in archive):
        raise RuntimeError(
            "Exact duplicate detected. Refusing to publish."
        )

    result = post_to_x(text)

    archive.append({
        "date": now.isoformat(),
        "text": text,
        "hash": digest,
        "result": result
    })

    ARCHIVE.write_text(
        json.dumps(archive, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Published:", text)


if __name__ == "__main__":
    main()
