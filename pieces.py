"""A prompt that remembers its pieces and who owns each (docs/prompts.md), so run.json can record them.

A `Prompt` is a plain str (it goes into workflows and JSON as one) with `.pieces`, a list of
{"owner", "from", "text"} in prompt order. Owners: "character", "main prompt", "preset", "style",
"fixed wording". Str operations return plain strs: build prompts with `join` and `fill`.
"""
from __future__ import annotations

import re


def piece(owner: str, text: str, source: str | None = None) -> dict:
    return {"owner": owner, "from": source, "text": text}


class Prompt(str):
    pieces: list[dict]

    def __new__(cls, text: str, found: list[dict]):
        self = super().__new__(cls, text)
        self.pieces = [p for p in found if p["text"].strip(" ,")]
        return self


def of(text: str, owner: str = "main prompt", source: str | None = None) -> Prompt:
    """text as one piece; a Prompt already knows its own."""
    return text if isinstance(text, Prompt) else Prompt(text, [piece(owner, text, source)])


def found(text: str) -> list[dict]:
    """A prompt's pieces; a plain str is a main prompt."""
    return [dict(p) for p in of(text).pieces]


def replace(text: str, old: str, new: str) -> Prompt:
    """str.replace that keeps the pieces."""
    return Prompt(text.replace(old, new), [{**p, "text": p["text"].replace(old, new)} for p in found(text)])


def trim_start(text: str, n: int) -> Prompt:
    """text without its first n characters; the pieces lose them too. The separators between pieces belong
    to nobody, so each piece is found in the text first."""
    out, end = [], 0
    for p in found(text):
        at = text.find(p["text"].strip(" ,"), end)
        start = end if at < 0 else at - (len(p["text"]) - len(p["text"].lstrip(" ,")))
        end = start + len(p["text"])
        out.append({**p, "text": p["text"][max(0, n - start):]})
    return Prompt(text[n:], out)


def join(texts, sep: str = ", ") -> Prompt:
    """The non-empty texts, each without surrounding commas, joined with sep (which is nobody's piece)."""
    kept = [t for t in texts if t and t.strip()]
    return Prompt(sep.join(t.strip().strip(",") for t in kept), [p for t in kept for p in found(t)])


def fill(template: str, source: str, /, _text: str | None = None, **blanks) -> Prompt:
    """Fixed wording with named {blanks}. A blank given a Prompt keeps its pieces; given a plain str it is part
    of the wording (a number, "on the left"). Other braces stay as they are. _text: the finished text, when the
    caller formats it another way (str.format)."""
    out, text, wording = [], "", ""
    for i, chunk in enumerate(re.split(r"\{(\w+)\}", template)):
        value = chunk if i % 2 == 0 else blanks.get(chunk, "{" + chunk + "}")
        text += value
        if isinstance(value, Prompt):
            out += [piece("fixed wording", wording, source), *found(value)]
            wording = ""
        else:
            wording += value
    out.append(piece("fixed wording", wording, source))
    return Prompt(text if _text is None else _text, out)
