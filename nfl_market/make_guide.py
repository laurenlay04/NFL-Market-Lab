"""Generate GUIDE.md from guide.json (the same text the website's Guide tab shows)."""
import json
from nfl_market.paths import DOCS, GUIDE_JSON
from pathlib import Path

g = json.loads(GUIDE_JSON.read_text())
out = ["# NFL Market Lab: How to use it\n", g["intro"]["what"] + "\n", f"> {g['intro']['bottom_line']}\n",
       "## 60-second tour\n"]
out += [f"- **{t['name']}**: {t['line']}" for t in g["tour"]]
for key, p in g["pages"].items():
    out.append(f"\n## {p['title']}\n\n{p['what']}\n\n**How to read it**\n")
    out += [f"{i}. {s}" for i, s in enumerate(p["how"], 1)]
    out.append(f"\n**Example.** {p['example']}\n\n**Watch out**\n")
    out += [f"- {s}" for s in p["watch_out"]]
out.append("\n## Glossary\n")
out += [f"- **{x['term']}**: {x['plain']}" for x in g["glossary"]]
out.append("\n## Weekly routine\n\nRun these in the project folder with the virtual environment active:\n")
out += [f"- {r['when']}: `{r['cmd']}`. {r['why']}" for r in g["routine"]]
out.append("\nStart the site with `python -m uvicorn nfl_market.api:app --reload` and open http://127.0.0.1:8000.\n")
(DOCS / "GUIDE.md").write_text("\n".join(out))
print("wrote GUIDE.md")
