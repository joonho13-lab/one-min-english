import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY 환경 변수가 설정되지 않았습니다.")

PASSAGES_FILE = "passages.json"
KST = timezone(timedelta(hours=9))
today_str = datetime.now(KST).strftime("%Y-%m-%d")

with open(PASSAGES_FILE, "r", encoding="utf-8") as f:
    passages = json.load(f)

if passages and passages[0].get("date") == today_str:
    print(f"이미 오늘({today_str}) 지문이 존재합니다. 종료합니다.")
    exit(0)

next_day = (passages[0].get("day", len(passages)) + 1) if passages else 1
recent_titles = [p.get("title", "") for p in passages[:15]]

prompt = f"""
Create a 1-minute English reading passage (about 130-160 words, 3 short paragraphs) for an intermediate-to-advanced Korean adult learner.
Rotate topics naturally among: workplace communication, decision-making, technology/AI, productivity, psychology, travel, health, and everyday insights.
Do NOT repeat any of these recent titles: {recent_titles}

Return ONLY a valid JSON object matching this exact schema:
{{
  "category": "Short 1-2 word English topic tag",
  "title": "Engaging English title",
  "passage": ["Paragraph 1 in English", "Paragraph 2 in English", "Paragraph 3 in English"],
  "translation": ["Paragraph 1 in natural Korean", "Paragraph 2 in natural Korean", "Paragraph 3 in natural Korean"],
  "vocab": [
    {{
      "word": "word or phrasal verb from the passage",
      "ipa": "/American IPA/",
      "meaning": "concise Korean meaning",
      "note": "brief pronunciation stress or usage tip in Korean"
    }}
  ],
  "grammar": [
    {{
      "point": "Concise Korean grammar title (e.g., 동명사 주어와 단수 취급, 관계대명사 that절, 구동사/전치사 용법, 분사구문 등)",
      "sentence": "Exact sentence or key clause quoted from the passage above",
      "explanation": "Clear Korean explanation of how this grammar works in context and any common mistake Korean learners make",
      "pattern": "Core formula or 1 short extra English example with Korean meaning"
    }}
  ],
  "tips": [
    "Reading aloud tip 1 in Korean (linking, intonation, or stress)",
    "Reading aloud tip 2 in Korean"
  ]
}}

Requirements:
- Include 6 to 8 useful words or expressions in "vocab".
- Include 3 to 4 practical grammar points in "grammar" that actually appear in the passage (focus on sentence structure, tenses, clauses, prepositions/phrasal verbs, or modifiers).
- Use accurate American English IPA enclosed in slashes (e.g. /ˈdræs.tɪk/).
- Ensure "passage" and "translation" have the exact same number of paragraphs (3).
"""

url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={API_KEY}"
payload = {
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {
        "responseMimeType": "application/json"
    }
}

RETRYABLE_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 5
new_entry = None

for attempt in range(1, MAX_ATTEMPTS + 1):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        raw_text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        parsed = json.loads(raw_text)
        if not all(k in parsed for k in ("title", "passage", "translation", "vocab", "grammar")):
            raise ValueError("응답 JSON에 필수 필드가 누락되었습니다.")
        new_entry = parsed
        break
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        print(f"[시도 {attempt}/{MAX_ATTEMPTS}] HTTP {e.code} 오류: {body[:300]}")
        if e.code in RETRYABLE_CODES and attempt < MAX_ATTEMPTS:
            wait_sec = 15 * attempt
            print(f"{wait_sec}초 후 재시도합니다...")
            time.sleep(wait_sec)
            continue
        raise
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as e:
        print(f"[시도 {attempt}/{MAX_ATTEMPTS}] 일시 오류: {e}")
        if attempt < MAX_ATTEMPTS:
            wait_sec = 15 * attempt
            print(f"{wait_sec}초 후 재시도합니다...")
            time.sleep(wait_sec)
            continue
        raise

new_entry["day"] = next_day
new_entry["date"] = today_str
passages.insert(0, new_entry)

with open(PASSAGES_FILE, "w", encoding="utf-8") as f:
    json.dump(passages, f, ensure_ascii=False, indent=2)

print(f"Day {next_day} ({today_str}) - '{new_entry['title']}' 추가 완료.")
