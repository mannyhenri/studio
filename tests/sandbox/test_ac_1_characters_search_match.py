"""AC-1 (characters-search): typing part of a name into the Characters page's search box shows only the characters whose
name contains it, ignoring case; the New character card stays first throughout.

Characters Ray Mercer, Maya Lin, Raymond Cho (saved in that order), in headless Chrome with a fresh profile:
  open #/characters   -> 3 character cards: Ray Mercer, Maya Lin, Raymond Cho
  type "ray"          -> cards Ray Mercer, Raymond Cho only
  change it to "MAYA" -> card Maya Lin only

The search box is the input on the Characters page with the placeholder "Find a character", typed into as a person
would (each change fires an input event, no Enter). A character card is a .ccard in the grid #cg that isn't the New
character card, named by its <h3>, and counts only while it is on screen (a card hidden with display:none is not shown).
This check needs Chrome (or Chromium, Edge, Brave) on the computer; without one it FAILS rather than skips."""
import asyncio
import json

import pytest

from test_screenplay_import import _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

NAMES = ["Ray Mercer", "Maya Lin", "Raymond Cho"]

SHOWN = "(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden')"
CARDS = f"[...document.querySelectorAll('#cg .ccard')].filter({SHOWN})"
FIRST = f"(c => c ? (c.querySelector('h3') || c).textContent.trim() : null)({CARDS}[0])"
CHARS = f"{CARDS}.filter(c => !c.classList.contains('newcard')).map(c => (c.querySelector('h3') || c).textContent.trim())"
BOX = "document.querySelector('input[placeholder=\"Find a character\"]')"


def search(text):
    return f"""(i => {{ if (!i) return false; i.focus(); i.value = {json.dumps(text)};
        i.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})({BOX})"""


def chars_are(names):
    return f"JSON.stringify({CHARS}) === {json.dumps(json.dumps(names))}"


@pytest.fixture(scope="module")
def box(scratch):
    assert scratch.get("/studio/api/characters") == [], "the empty sandbox should start with no characters"
    for name in NAMES:
        scratch.post("/studio/api/characters", {"name": name, "look": ""})
    assert [c["name"] for c in scratch.get("/studio/api/characters")] == NAMES
    return scratch


def test_ac_1_typing_part_of_a_name_shows_only_the_matching_characters(box, tmp_path):
    assert chrome() is not None, f"AC-1 needs a browser: {WHY_NOT}"

    async def run(page):
        seen, did = {}, {}
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/characters"})
        await page.until(chars_are(NAMES))
        seen["open"] = {"chars": await page.js(CHARS), "first": await page.js(FIRST)}

        did["type ray"] = await page.js(search("ray"))
        await page.until(chars_are(["Ray Mercer", "Raymond Cho"]))
        seen["ray"] = {"chars": await page.js(CHARS), "first": await page.js(FIRST)}

        did["type MAYA"] = await page.js(search("MAYA"))
        await page.until(chars_are(["Maya Lin"]))
        seen["maya"] = {"chars": await page.js(CHARS), "first": await page.js(FIRST)}
        return seen, did

    (seen, did), errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert seen["open"] == {"chars": NAMES, "first": "New character"}, seen
    assert all(did.values()), did
    assert seen["ray"] == {"chars": ["Ray Mercer", "Raymond Cho"], "first": "New character"}, seen
    assert seen["maya"] == {"chars": ["Maya Lin"], "first": "New character"}, seen
    assert not errors, errors
