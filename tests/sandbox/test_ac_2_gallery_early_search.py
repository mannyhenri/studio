"""AC-2 (gallery-early-search): when the search box is typed into and then emptied again before the Gallery list has
arrived, every item shows once the list appears.

Three pictures flux_00001_.png, flux_00002_.png, zimage_00001_.png in an empty sandbox, in headless Chrome with a fresh
profile, every /studio/api/gallery request held back by Chrome until the typing is done:
  open #/gallery, the list not there yet (no tiles, no count)
  type "00002", then empty the box (an input event each time, no Enter)
  let the list through -> count "3 items", 3 tiles (flux_00001_.png, flux_00002_.png, zimage_00001_.png in any order),
                          search box empty, Clear filters hidden

The hold is Chrome's own request interception (Fetch domain), released only after the typing, so "before the list
arrives" is certain rather than a race against a timer. The search box is the Gallery's .filters input[type=text]; a tile
is identified by the filename in its preview's URL; Clear filters is the element in .filters whose text is exactly that,
hidden when it takes up no room or is visibility:hidden or display:none. This check needs Chrome (or Chromium, Edge,
Brave) on the computer; without one it FAILS rather than skips."""
import asyncio
import json
import os

import pytest
from PIL import Image

from test_screenplay_import import Page, _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

PICTURES = ["flux_00001_.png", "flux_00002_.png", "zimage_00001_.png"]

COUNT = "(e => e ? e.textContent.trim() : null)(document.querySelector('#cnt'))"
SEARCH = "document.querySelector('.filters input[type=text]')"
TILES = """[...document.querySelectorAll('#g .tile')].map(t => { const m = t.querySelector('img, video');
    const src = m ? (m.getAttribute('src') || '') + ' ' + (m.getAttribute('poster') || '') : '';
    const f = /filename=([^&\\s]+)/.exec(src); return f ? decodeURIComponent(f[1]) : '?'; })"""
LINK = """[...document.querySelectorAll('.filters *')].filter(e => e.textContent.trim() === 'Clear filters'
    && ![...e.children].some(c => c.textContent.trim() === 'Clear filters'))"""
SHOWN = "(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none')"
LINK_SHOWN = f"{LINK}.some({SHOWN})"
HELD = "({tiles: document.querySelectorAll('#g .tile').length, count: " + COUNT + "})"


def search(text):
    return f"""(i => {{ if (!i) return false; i.focus(); i.value = {json.dumps(text)};
        i.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})({SEARCH})"""


class HoldingPage(Page):
    """The same tab driver, also keeping the ids of the requests Chrome has paused (Fetch.requestPaused)."""

    def __init__(self, page):
        super().__init__(page.ws)
        self.n, self.errors, self.paused = page.n, page.errors, []

    async def call(self, method, params=None):
        self.n += 1
        me = self.n
        await self.ws.send_json({"id": me, "method": method, "params": params or {}})
        while True:
            msg = await asyncio.wait_for(self.ws.receive_json(), 30)
            meth, p = msg.get("method"), msg.get("params", {})
            if meth == "Fetch.requestPaused":
                self.paused.append(p["requestId"])
            elif meth == "Runtime.exceptionThrown":
                self.errors.append(p["exceptionDetails"].get("exception", {}).get("description", "exception"))
            elif meth == "Runtime.consoleAPICalled" and p.get("type") == "error":
                self.errors.append(" ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))
            elif meth == "Network.responseReceived" and p["response"]["status"] >= 400:
                self.errors.append(f"HTTP {p['response']['status']} {p['response']['url']}")
            if msg.get("id") == me:
                return msg.get("result", {})

    async def release(self):
        """Let every held Gallery request through and stop holding new ones."""
        while self.paused:
            await self.call("Fetch.continueRequest", {"requestId": self.paused.pop(0)})
        await self.call("Fetch.disable")
        while self.paused:
            await self.call("Fetch.continueRequest", {"requestId": self.paused.pop(0)})


@pytest.fixture(scope="module")
def box(scratch):
    out = os.path.join(scratch.run, "output")
    os.makedirs(out, exist_ok=True)
    assert scratch.get("/studio/api/gallery") == [], "the empty sandbox's Gallery should start empty"
    for name in PICTURES:
        Image.new("RGB", (8, 8), (128, 128, 128)).save(os.path.join(out, name))
    assert sorted(i["filename"] for i in scratch.get("/studio/api/gallery")) == PICTURES
    return scratch


def test_ac_2_a_search_emptied_before_the_list_arrives_shows_everything(box, tmp_path):
    assert chrome() is not None, f"AC-2 needs a browser: {WHY_NOT}"

    async def run(first):
        page = HoldingPage(first)
        seen, did = {}, {}
        await page.call("Fetch.enable", {"patterns": [{"urlPattern": "*/studio/api/gallery*", "requestStage": "Request"}]})
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/gallery"})
        did["search box on screen"] = await page.until(f"!!({SEARCH})")
        for _ in range(80):                            # each call reads the pause events Chrome has sent so far
            if page.paused:
                break
            await page.until("true")
            await asyncio.sleep(0.25)
        did["gallery request held"] = bool(page.paused)
        seen["held"] = await page.js(HELD)

        did["type 00002"] = await page.js(search("00002"))
        did["empty the box"] = await page.js(search(""))
        seen["typed"] = await page.js(HELD)

        await page.release()
        await page.until(f"!!{COUNT}")
        seen["arrived"] = {"count": await page.js(COUNT), "tiles": sorted(await page.js(TILES) or []),
                           "search": await page.js(f"(i => i ? i.value : null)({SEARCH})"), "link": await page.js(LINK_SHOWN)}
        return seen, did

    (seen, did), errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert all(did.values()), did
    assert seen["held"] == {"tiles": 0, "count": ""}, seen          # the list really wasn't there while typing
    assert seen["typed"] == {"tiles": 0, "count": ""}, seen
    assert seen["arrived"] == {"count": "3 items", "tiles": PICTURES, "search": "", "link": False}, seen
    assert not errors, errors
