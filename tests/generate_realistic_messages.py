"""
One-time script: uses GPT-4o-mini to generate 300 realistic HR recognition messages
(~25-30 per category × 10 categories) and saves them to tests/data/realistic_messages.json.
Cost: ~$0.05-0.10
"""

import os, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from openai import OpenAI

API_KEY = os.environ.get("OPENAI_API_KEY")
if not API_KEY:
    env_path = Path(__file__).parent.parent / "backend" / ".env"
    for line in env_path.read_text().splitlines():
        if line.startswith("OPENAI_API_KEY="):
            API_KEY = line.split("=", 1)[1].strip()

client = OpenAI(api_key=API_KEY)

CATEGORIES = {
    "Collaboration & Teamwork": "helping teammates, cross-team work, supporting others, morale, inclusion, being a team player",
    "Customer Impact": "helping customers, resolving complaints, improving customer satisfaction, client-facing wins, going above and beyond for clients",
    "Execution & Delivery": "delivering projects on time, reliability, finishing what they started, quality of output, meeting deadlines under pressure",
    "Innovation & Problem Solving": "coming up with new ideas, fixing root problems, creative thinking, process improvements, building something new",
    "Leadership & Influence": "mentoring, stepping up, inspiring others, leading without a title, making decisions under pressure, guiding a team",
    "Learning & Growth": "taking on new skills, growing from feedback, pushing outside comfort zone, continuous improvement, upskilling",
    "Values & Culture": "living company values, integrity, fairness, showing up with the right attitude, ethics, psychological safety",
    "Operational Excellence": "improving efficiency, reducing errors, standardising processes, making things run smoother, removing friction",
}

PROMPT_TEMPLATE = """You are an HR professional writing genuine employee recognition award messages.

Generate {n} unique, realistic recognition messages for the category: **{category}**
({description})

Requirements:
- Each message should sound like it was written by a real manager or colleague — natural, specific, occasionally imperfect
- Mix writing styles: some formal, some casual, some short (1-2 sentences), some longer (3-4 sentences)  
- Use a variety of tones: warm, professional, enthusiastic, matter-of-fact
- Reference realistic workplace scenarios (projects, meetings, crises, launches, reviews, onboarding new hires, customer calls, etc.)
- Vary sentence structures — avoid starting every message the same way
- Include realistic details: cut deployment time by 40%, stayed until 9pm, presented to C-suite, unblocked 3 teams, etc.
- Do NOT include employee names (use "they/them" or "this person" or no pronoun)
- Each message on its own line, no numbering, no bullet points, no blank lines between messages

Output only the {n} messages, one per line."""

def generate_messages_for_category(category: str, description: str, n: int = 30) -> list[str]:
    prompt = PROMPT_TEMPLATE.format(category=category, description=description, n=n)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=1.1,
        max_tokens=3000,
    )
    raw = response.choices[0].message.content.strip()
    messages = [line.strip() for line in raw.splitlines() if line.strip()]
    return messages


def main():
    out_path = Path(__file__).parent / "data" / "realistic_messages.json"
    out_path.parent.mkdir(exist_ok=True)

    # Load existing if resuming
    if out_path.exists():
        existing = json.loads(out_path.read_text())
        print(f"Resuming — {len(existing)} categories already done")
    else:
        existing = {}

    total_messages = 0
    for category, description in CATEGORIES.items():
        if category in existing:
            print(f"  SKIP {category} (already generated)")
            total_messages += len(existing[category])
            continue

        print(f"  Generating: {category} ...", end="", flush=True)
        try:
            msgs = generate_messages_for_category(category, description, n=30)
            existing[category] = msgs
            total_messages += len(msgs)
            print(f" {len(msgs)} messages")
            out_path.write_text(json.dumps(existing, indent=2))
            time.sleep(0.5)  # gentle rate limiting
        except Exception as e:
            print(f" ERROR: {e}")
            continue

    print(f"\nDone. {total_messages} total messages saved to {out_path}")
    print("Sample from 'Innovation & Problem Solving':")
    for m in existing.get("Innovation & Problem Solving", [])[:3]:
        print(f"  - {m}")


if __name__ == "__main__":
    main()
