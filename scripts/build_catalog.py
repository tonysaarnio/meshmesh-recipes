#!/usr/bin/env python3
"""Regenerate catalog.json from recipes/*/recipe.md.

Each recipe.md starts with: `# RC-<id> <Area> · <Title>`. The catalog area comes from the
tens digit of the ID (0-1 Foundation, 2 Catalog, 3 Quoting, 4 Deal Desk, 5 Documents,
6 Lifecycle, 7 Enablement, 8 Analytics). Use --check to fail if catalog.json is stale.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AREAS = {0: "Foundation", 1: "Foundation", 2: "Catalog", 3: "Quoting", 4: "Deal Desk",
         5: "Documents", 6: "Lifecycle", 7: "Enablement", 8: "Analytics"}
H1 = re.compile(r"^# (RC-(\d+)) [^·]+· (.+)$")

items = []
for d in sorted((ROOT / "recipes").iterdir()):
    if not d.is_dir():
        continue
    m = H1.match((d / "recipe.md").read_text(encoding="utf-8").splitlines()[0])
    if not m:
        sys.exit(f"{d.name}/recipe.md: first line must be '# RC-NN Area · Title'")
    items.append({"id": m[1], "title": m[3].strip(), "area": AREAS[int(m[2]) // 10],
                  "folder": f"recipes/{d.name}", "standard": False,
                  "files": sum(1 for f in d.rglob("*") if f.is_file())})
out = json.dumps({"count": len(items), "items": items}, indent=1, ensure_ascii=False) + "\n"
target = ROOT / "catalog.json"
if "--check" in sys.argv:
    sys.exit(0 if target.exists() and target.read_text() == out else "catalog.json is stale")
target.write_text(out, encoding="utf-8")
print(f"wrote {len(items)} items")
