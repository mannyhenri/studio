"""AC-2 (gallery-sort-order): in the Gallery, a person picks Oldest first, reloads, and the grid is still oldest first with the
choice still reading Oldest first; picking Newest first restores newest first. The choice is kept in localStorage
studio.gorder ("oldest" / "newest"), through Studio's store helper (JSON-encoded).

Three pictures made on 2026-01-01 (a.png), 2026-06-01 (b.png) and 2026-12-01 (c.png), in headless Chrome with a fresh profile:
  open #/gallery            -> the sort choice reads 'Newest first'; tiles c, b, a
  pick 'Oldest first'       -> tiles a, b, c; studio.gorder = "oldest"
  reload #/gallery          -> still 'Oldest first'; tiles a, b, c
  pick 'Newest first'       -> tiles c, b, a; studio.gorder = "newest"

The sort choice is found as the <select> in the Gallery's .filters row whose options read exactly 'Newest first' and
'Oldest first'; a tile is identified by the filename in its preview's URL. This check needs Chrome (or Chromium, Edge,
Brave) on the computer; without one it FAILS rather than skips, so it can't pass without being run."""
import asyncio
import datetime
import json
import os

import pytest
from PIL import Image

from test_screenplay_import import _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

DATES = {"a.png": (2026, 1, 1), "b.png": (2026, 6, 1), "c.png": (2026, 12, 1)}

SORT = """[...document.querySelectorAll('.filters select')].find(s => JSON.stringify([...s.options].map(o => o.textContent.trim()))
    === JSON.stringify(['Newest first', 'Oldest first']))"""
CHOICE = f"(s => s ? s.options[s.selectedIndex].textContent.trim() : null)({SORT})"
TILES = """[...document.querySelectorAll('#g .tile')].map(t => { const m = t.querySelector('img, video');
    const src = m ? (m.getAttribute('src') || '') + ' ' + (m.getAttribute('poster') || '') : '';
    const f = /filename=([^&\\s]+)/.exec(src); return f ? decodeURIComponent(f[1]) : '?'; })"""
STORED = "(v => v == null ? null : JSON.parse(v))(localStorage.getItem('studio.gorder'))"


def _stamp(y, m, d):
    return datetime.datetime(y, m, d, 12, 0, 0, tzinfo=datetime.timezone.utc).timestamp()


def pick(label):
    return f"""(s => {{ const o = [...s.options].find(o => o.textContent.trim() === {label!r}); s.value = o.value;
        s.dispatchEvent(new Event('change', {{bubbles: true}})); return true; }})({SORT})"""


def tiles_are(names):
    return f"JSON.stringify({TILES}) === {json.dumps(json.dumps(names))}"


@pytest.fixture(scope="module")
def box(scratch):
    out = os.path.join(scratch.run, "output")
    os.makedirs(out, exist_ok=True)
    assert scratch.get("/studio/api/gallery") == [], "the empty sandbox's Gallery should start empty"
    for name, ymd in DATES.items():
        path = os.path.join(out, name)
        Image.new("RGB", (8, 8), (128, 128, 128)).save(path)
        t = _stamp(*ymd)
        os.utime(path, (t, t))
    return scratch


def test_ac_2_oldest_first_is_chosen_remembered_and_undone(box, tmp_path):
    assert chrome() is not None, f"AC-2 needs a browser: {WHY_NOT}"

    async def run(page):
        seen = {}
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/gallery"})
        await page.until("document.querySelectorAll('#g .tile').length === 3")
        seen["default_choice"] = await page.js(CHOICE)
        seen["default_tiles"] = await page.js(TILES)

        seen["picked_old"] = await page.js(pick("Oldest first")) if await page.js(f"!!({SORT})") else False
        await page.until(tiles_are(["a.png", "b.png", "c.png"]))
        seen["old_tiles"] = await page.js(TILES)
        seen["old_stored"] = await page.js(STORED)

        await page.call("Page.reload", {"ignoreCache": True})
        await page.until(f"document.querySelectorAll('#g .tile').length === 3 && !!({SORT})")
        await page.until(tiles_are(["a.png", "b.png", "c.png"]))
        seen["reload_choice"] = await page.js(CHOICE)
        seen["reload_tiles"] = await page.js(TILES)

        seen["picked_new"] = await page.js(pick("Newest first")) if await page.js(f"!!({SORT})") else False
        await page.until(tiles_are(["c.png", "b.png", "a.png"]))
        seen["new_tiles"] = await page.js(TILES)
        seen["new_stored"] = await page.js(STORED)
        return seen

    seen, errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert seen["default_choice"] == "Newest first", seen
    assert seen["default_tiles"] == ["c.png", "b.png", "a.png"], seen
    assert seen["picked_old"] is True, seen
    assert seen["old_tiles"] == ["a.png", "b.png", "c.png"], seen
    assert seen["old_stored"] == "oldest", seen
    assert seen["reload_choice"] == "Oldest first", seen
    assert seen["reload_tiles"] == ["a.png", "b.png", "c.png"], seen
    assert seen["picked_new"] is True, seen
    assert seen["new_tiles"] == ["c.png", "b.png", "a.png"], seen
    assert seen["new_stored"] == "newest", seen
    assert not errors, errors
