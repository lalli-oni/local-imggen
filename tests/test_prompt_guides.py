"""docs/prompting/: each guide names real presets, every model preset is covered, README links resolve."""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "docs" / "prompting"
# Presets with no guide on purpose (legacy SDXL, comparison-only, or not a model of their own).
UNGUIDED = {"draft", "wallpaper", "wallpaper_ultrawide", "wallpaper_sdxl", "wallpaper_ultrawide_sdxl", "icon",
            "dreamshaper", "sdxl_ref", "dreamshaper_ref", "kontext", "hidream", "wallpaper_ref"}


def _presets():
    return set(tomllib.loads((ROOT / "config.toml").read_text())["presets"])


def _guide_presets(path):
    m = re.search(r"^presets: (.+)$", path.read_text(), re.M)
    assert m, f"{path.name} has no 'presets:' front matter line"
    return {p.strip().split(" ")[0].strip("`") for p in m.group(1).split(",")}


def test_guides_name_real_presets_and_cover_the_rest():
    covered = set()
    for g in GUIDES.glob("*.md"):
        if g.name in ("README.md", "lora.md"):
            continue
        names = _guide_presets(g)
        assert names <= _presets(), f"{g.name}: unknown presets {names - _presets()}"
        covered |= names
    missing = _presets() - covered - UNGUIDED
    assert not missing, f"presets with no prompt guide (add one or list in UNGUIDED): {sorted(missing)}"


def test_readme_links_resolve():
    text = (GUIDES / "README.md").read_text()
    links = re.findall(r"\]\(([\w.-]+\.md)\)", text)
    assert links
    for l in links:
        assert (GUIDES / l).exists(), l


def test_every_guide_has_an_ab_log():
    for g in GUIDES.glob("*.md"):
        if g.name != "README.md":
            assert "## A/B log" in g.read_text(), g.name
