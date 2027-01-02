"""The public GitHub Pages site (site/): every local link and image exists, and nothing private is in it."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
COMPARE = SITE / "compare"
PRIVATE = re.compile(r"/mnt/|/home/|[A-Z]:\\|\blalli\b(?!-oni)|Þór|trycloudflare|tunnel|[\w.]+@[\w-]+\.\w+", re.I)


def test_pages_link_only_to_files_in_the_site():
    for page in SITE.rglob("*.html"):
        for ref in re.findall(r'(?<![.\w])(?:src|href)="([^"#]+)"', page.read_text(encoding="utf-8")):
            if "://" in ref:
                continue
            assert not ref.startswith("/"), f"{page.name}: {ref} breaks under /local-imggen/"
            target = page.parent / ref
            assert (target / "index.html" if target.is_dir() else target).is_file(), f"{page.name}: {ref}"


def test_comparison_data_has_its_images():
    data = json.loads((COMPARE / "data.json").read_text(encoding="utf-8"))
    ids = [m["id"] for m in data["models"]]
    names = ["qwen-seeds-all"]
    for model in ids:
        if data["sceneModels"][model]:
            names += [f"{s['id']}-{model}-{n}" for s in data["scenes"] for n in range(1, 5)]
        if data["loraModels"][model]:
            names += [f"lora-{p}-{model}" for p in range(len(data["loraPrompts"]))]
    names += [f"edit-{e['id']}-{m}-{n}" for e in data["edits"] for m in ids for n in (1, 2)]
    assert [n for n in names if not (COMPARE / "img" / f"{n}.jpg").is_file()] == []
    assert all(len(r) == len(ids) + 1 for t in data["tables"] for r in t["rows"])
    assert all(len(e["v"]) == len(ids) for e in data["edits"])


def test_nothing_private_is_published():
    for f in SITE.rglob("*"):
        if f.suffix in (".html", ".json"):
            hit = PRIVATE.search(f.read_text(encoding="utf-8"))
            assert not hit, f"{f.relative_to(SITE)}: {hit.group()}"
