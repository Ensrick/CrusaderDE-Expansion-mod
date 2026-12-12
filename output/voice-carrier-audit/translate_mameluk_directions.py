import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
translations = {
    "very loud": "بصوت عالٍ جداً",
    "firm projection": "نبرة قوية وحازمة",
    "quick clipped delivery": "إلقاء سريع ومقتضب",
    "emphatic refusal": "رفض قاطع",
    "determined projection": "نبرة قوية وعازمة",
    "shouted at full volume": "صراخ بأعلى الصوت",
    "fierce projection": "نبرة شرسة وقوية",
    "forceful projection": "نبرة قوية وحادة",
    "loud and projected": "بصوت عالٍ وواضح",
    "disappointed and uncertain": "بخيبة وتردد",
    "brief clipped delivery": "إلقاء قصير ومقتضب",
    "firm refusal": "رفض حازم",
}
inventory_path = root / "EXPANSION_VOICE_INVENTORY.json"
original = json.loads(inventory_path.read_text(encoding="utf-8"))
draft = json.loads(json.dumps(original))
unit = next(u for u in draft["units"] if u["script"] == "MAMELUK_RIDER_VOICE_SCRIPT.md")
script_path = root / unit["script"]
script = script_path.read_text(encoding="utf-8")
prompts = []
for entry in unit["entries"]:
    old_prompt = "[" + ", ".join(entry["directions"]) + "] " + entry["spokenText"]
    entry["directions"] = [translations[cue] for cue in entry["directions"]]
    new_prompt = "[" + "، ".join(entry["directions"]) + "] " + entry["spokenText"]
    row = next(line for line in script.splitlines() if line.startswith("| " + entry["file"] + " |"))
    assert old_prompt in row
    script = script.replace(row, row.replace(old_prompt, new_prompt))
    prompts.append((entry["file"], new_prompt))
script = script.replace("Revision 2, 2026-10-03.", "Revision 3, 2026-10-04.")
script = script.replace("direction cues. Copy the Arabic recording-prompt cell only.",
    "direction cues, now entirely in Arabic. Spoken dialogue is unchanged.\n"
    "For individual copy buttons, use [the recording prompts](MAMELUK_RIDER_RECORDING_PROMPTS.md).\n"
    "Copy only the contents of each code block; filenames remain outside them.")
script_path.write_text(script, encoding="utf-8")
inventory_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
copy_path = root / "MAMELUK_RIDER_RECORDING_PROMPTS.md"
copy_text = "# Mameluk Rider — individual recording prompts\n\n"
copy_text += "2026-10-04. Arabic directions and unchanged Arabic dialogue. Each block is one\n"
copy_text += "complete recording prompt. Copy the block contents only; the filename is outside.\n"
copy_text += "The three bracketed directions guide delivery and are not spoken.\n\n"
copy_text += "\n\n".join(name + "\n\n```\n" + prompt + "\n```" for name, prompt in prompts) + "\n"
copy_path.write_text(copy_text, encoding="utf-8")
audit_path = root / "scripts/audit-voice-carriers.py"
audit = audit_path.read_text(encoding="utf-8")
assert "match[1].split(',')" in audit
audit_path.write_text(audit.replace("match[1].split(',')", "re.split(r'[,،]', match[1])"), encoding="utf-8")

# Verify the copy blocks contain only the intended Arabic prompt, without hidden
# bidirectional controls or labels, and preserve every existing spoken phrase.
saved = copy_path.read_text(encoding="utf-8")
blocks = re.findall(r"```\n(.*?)\n```", saved, flags=re.S)
assert blocks == [prompt for _, prompt in prompts] and len(blocks) == 20
assert all(not re.search(r"[A-Za-z\u200e\u200f\u202a-\u202e\u2066-\u2069]", p) for p in blocks)
for before, after in zip(original["units"], draft["units"]):
    if before["script"] != unit["script"]:
        assert before == after
    else:
        for a, b in zip(before["entries"], after["entries"]):
            assert {k:v for k,v in a.items() if k != "directions"} == {k:v for k,v in b.items() if k != "directions"}
print("PASS: 20 Arabic-only copy blocks; dialogue, carrier slots, and other unit scripts unchanged")
