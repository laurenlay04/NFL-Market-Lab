#!/bin/sh
# One-time cleanup after unzipping the new layout OVER your existing project folder.
# Removes ONLY the old flat copies of files that now live inside nfl_market/. Never touches
# nfl_market.db, .venv or anything else.
for f in api build_dataset db edge_test hypothesis_lab kalshi_backfill kalshi_pull make_guide model nfl_pull predict score_journal slip stats_pull; do
  if [ -f "$f.py" ] && [ -n "$(find nfl_market -name "$f.py")" ]; then rm "$f.py" && echo "removed old $f.py"; fi
done
[ -d static ] && [ -d nfl_market/static ] && rm -rf static && echo "removed old static/"
[ -f guide.json ] && [ -f nfl_market/guide.json ] && rm guide.json && echo "removed old guide.json"
[ -f GUIDE.md ] && [ -f docs/GUIDE.md ] && rm GUIDE.md && echo "removed old GUIDE.md"
[ -f predictions_journal.csv ] && [ -f data/predictions_journal.csv ] && rm predictions_journal.csv && echo "removed old predictions_journal.csv"
echo "done. Start the site with: make serve"
