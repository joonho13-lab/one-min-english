import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY 환경 변수가 설정되지 않았습니다.")

PASSAGES_FILE = "passages.json"
KST = timezone(timedelta(hours=9))
today_str = datetime.now(KST).strftime("%Y-%m-%d")

# 기존 지문 불러오기
with open(PASSAGES_FILE, "r", encoding="utf-8") as f:
    passages = json.load(f)

# 오늘 날짜 지문이 이미 있으면 중복 생성 방지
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
  "tips": [
    "Reading aloud tip 1 in Korean (linking, intonation, or stress)",
    "Reading aloud tip 2 in Korean"
  ]
}}

Requirements:
- Include 6 to 8 useful words or expressions in "vocab".
- Use accurate American English IPA enclosed in slashes (e.g. /ˈdræs.tɪk/).
- Ensure "passage" and "translation" have the exact same number of paragraphs (3).
"""

url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={API_KEY}"
payload = {
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {
        "responseMimeType": "application/json",
        "temperature": 0.8
    }
}

req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    print("API 오류:", e.read().decode("utf-8"))
    raise

raw_text = result["candidates"][0]["content"]["parts"][0]["text"]
new_entry = json.loads(raw_text)

# 메타데이터 부여 후 맨 앞에 추가
new_entry["day"] = next_day
new_entry["date"] = today_str
passages.insert(0, new_entry)

with open(PASSAGES_FILE, "w", encoding="utf-8") as f:
    json.dump(passages, f, ensure_ascii=False, indent=2)

print(f"Day {next_day} ({today_str}) - '{new_entry['title']}' 추가 완료.")
