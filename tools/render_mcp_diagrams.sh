#!/bin/sh
# Render the local architecture and onboarding PlantUML sources.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
command -v plantuml >/dev/null 2>&1 || { echo 'plantuml is required' >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo 'python3 is required' >&2; exit 1; }
command -v dot >/dev/null 2>&1 || { echo 'Graphviz dot is required' >&2; exit 1; }
for family in mcp onboarding; do
cd "$root/docs/diagrams/$family"
for source in *.puml; do
  name=${source%.puml}
  [ "$name" = theme ] && continue
  destination="$root/site/assets/diagrams/$family-$name.svg"
  temporary="$destination.tmp"
  trap 'rm -f "$temporary"' EXIT HUP INT TERM
  plantuml -tsvg -charset UTF-8 -pipe < "$name.puml" > "$temporary"
  python3 - "$temporary" "$name" "$name.puml" "$family" <<'PYMETA'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
asset, name, source, family = sys.argv[1:]
ns = "http://www.w3.org/2000/svg"
ET.register_namespace("", ns)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
root = ET.parse(asset).getroot()
lines = Path(source).read_text().splitlines()
title_text = next(line.removeprefix("title ") for line in lines if line.startswith("title "))
caption = next(line.removeprefix("caption ") for line in lines if line.startswith("caption "))
for element in root.iter():
    if element.tag.rsplit("}", 1)[-1] in {"script", "foreignObject"}:
        raise SystemExit("Unexpected active SVG content")
    for key, value in element.attrib.items():
        if key.rsplit("}", 1)[-1] == "href" and not value.startswith("#"):
            raise SystemExit("Unexpected external SVG reference")
title = ET.Element(f"{{{ns}}}title", {"id": f"{family}-{name}-title"})
title.text = title_text
desc = ET.Element(f"{{{ns}}}desc", {"id": f"{family}-{name}-desc"})
desc.text = caption + ". Static architecture illustration. A detailed text equivalent accompanies this figure in the Sentinel architecture documentation."
root.insert(0, title)
root.insert(1, desc)
root.set("role", "img")
root.set("aria-labelledby", f"{family}-{name}-title {family}-{name}-desc")
ids = {element.get("id") for element in root.iter()}
assert all(value in ids for value in root.get("aria-labelledby").split())
ET.ElementTree(root).write(asset, encoding="unicode")
PYMETA
  mv "$temporary" "$destination"
  trap - EXIT HUP INT TERM
done
done
