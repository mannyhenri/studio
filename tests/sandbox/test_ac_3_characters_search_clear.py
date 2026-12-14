"""AC-3 (characters-search): emptying the search box shows every character again, in the same order, and
"No character matches" is gone.

Characters Ray Mercer, Maya Lin, Raymond Cho (saved in that order), in headless Chrome with a fresh profile:
  open #/characters -> cards Ray Mercer, Maya Lin, Raymond Cho
  type "zz"         -> no character cards, "No character matches" shown
  empty the box     -> cards Ray Mercer, Maya Lin, Raymond Cho in that order; "No character matches" gone

The search box is the input on the Characters page with the placeholder "Find a character"; it is typed into and then
emptied as a person would (an input event each time, no Enter, no other button). A character card is a .ccard in the grid
#cg that isn't the New character card, named by its <h3>, and counts only while it is on screen. "No character matches"
is any element on the page whose text is exactly that, counted only while it is on screen. This check needs Chrome (or
Chromium, Edge, Brave) on the computer; without one it FAILS rather than skips."""
import asyncio
import json

import pytest

from test_screenplay_import import _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

NAMES = ["Ray Mercer", "Maya Lin", "Raymond Cho"]

SHOWN = "(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden')"
CARDS = f"[...document.querySelectorAll('#cg .ccard')].filter({SHOWN})"
CHARS = f"{CARDS}.filter(c => !c.classList.contains('newcard')).map(c => (c.querySelector('h3') || c).textContent.trim())"
MESSAGE = f"""[...document.querySelectorAll('#main *, body *')].some(e => e.textContent.trim() === 'No character matches'
    && ![...e.children].some(c => c.textContent.trim() === 'No character matches') && {SHOWN}(e))"""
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


def test_ac_3_emptying_the_search_shows_every_character_again(box, tmp_path):
    assert chrome() is not None, f"AC-3 needs a browser: {WHY_NOT}"

    async def run(page):
        seen, did = {}, {}
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/characters"})
        await page.until(chars_are(NAMES))
        seen["open"] = {"chars": await page.js(CHARS), "message": await page.js(MESSAGE)}

        did["type zz"] = await page.js(search("zz"))
        await page.until(f"{chars_are([])} && {MESSAGE}")
        seen["zz"] = {"chars": await page.js(CHARS), "message": await page.js(MESSAGE)}

        did["empty the box"] = await page.js(search(""))
        await page.until(f"{chars_are(NAMES)} && !({MESSAGE})")
        seen["cleared"] = {"chars": await page.js(CHARS), "message": await page.js(MESSAGE)}
        return seen, did

    (seen, did), errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert seen["open"] == {"chars": NAMES, "message": False}, seen
    assert all(did.values()), did
    assert seen["zz"] == {"chars": [], "message": True}, seen
    assert seen["cleared"] == {"chars": NAMES, "message": False}, seen
    assert not errors, errors
