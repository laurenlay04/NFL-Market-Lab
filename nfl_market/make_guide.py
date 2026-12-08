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
out.append("\n## Weekly routine\n\nThe site keeps its own data fresh while it is running; there is nothing to run by hand for prices, games, predictions, stats or news.\n")
out += [f"- {r['when']}: `{r['cmd']}`. {r['why']}" for r in g["routine"]]
out.append("\nStart the site by double-clicking `start.command` in the project folder (or `make start`); it opens http://127.0.0.1:8000.\n")
(DOCS / "GUIDE.md").write_text("\n".join(out))
print("wrote GUIDE.md")
