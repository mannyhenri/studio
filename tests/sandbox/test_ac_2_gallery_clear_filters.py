"""AC-2 (gallery-filter-count-clear): clicking Clear filters resets the search, the type and the model together, shows
every item with the count "M items", hides the link, and leaves the sort order as it was.

Three pictures made on 2026-01-01 (flux_00001_.png), 2026-06-01 (flux_00002_.png) and 2026-12-01 (zimage_00001_.png),
in headless Chrome with a fresh profile:
  sort Oldest first, type Pictures, model flux, search "0000"   -> "2 of 3 items"
  click Clear filters   -> search box empty, All chip on, model "Every model", "3 items", link hidden,
                           sort still "Oldest first" (studio.gorder still "oldest"),
                           tiles flux_00001_.png, flux_00002_.png, zimage_00001_.png
  reload #/gallery      -> All chip still on, "3 items"

The count is the Gallery's #cnt. The link is the element in the Gallery's .filters row whose text is exactly
"Clear filters", clicked as a person would; hidden means it takes up no room on the page or is visibility:hidden (a
disabled link still showing fails). A tile is identified by the filename in its preview's URL. This check needs Chrome
(or Chromium, Edge, Brave) on the computer; without one it FAILS rather than skips, so it can't pass without being run."""
import asyncio
import datetime
import json
import os

import pytest
from PIL import Image

from test_screenplay_import import _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

DATES = {"flux_00001_.png": (2026, 1, 1), "flux_00002_.png": (2026, 6, 1), "zimage_00001_.png": (2026, 12, 1)}
OLDEST = ["flux_00001_.png", "flux_00002_.png", "zimage_00001_.png"]

COUNT = "(e => e ? e.textContent.trim() : null)(document.querySelector('#cnt'))"
LINK = """[...document.querySelectorAll('.filters *')].filter(e => e.textContent.trim() === 'Clear filters'
    && ![...e.children].some(c => c.textContent.trim() === 'Clear filters'))"""
SHOWN = "(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none')"
LINK_SHOWN = f"{LINK}.some({SHOWN})"
SEARCH = "document.querySelector('.filters input[type=text]')"
MODEL = "[...document.querySelectorAll('.filters select')].find(s => s.options.length && s.options[0].textContent.trim() === 'Every model')"
SORT = """[...document.querySelectorAll('.filters select')].find(s => JSON.stringify([...s.options].map(o => o.textContent.trim()))
    === JSON.stringify(['Newest first', 'Oldest first']))"""
CHIP_ON = "[...document.querySelectorAll('.filters .chip.on')].map(c => c.textContent.trim())"
TILES = """[...document.querySelectorAll('#g .tile')].map(t => { const m = t.querySelector('img, video');
    const src = m ? (m.getAttribute('src') || '') + ' ' + (m.getAttribute('poster') || '') : '';
    const f = /filename=([^&\\s]+)/.exec(src); return f ? decodeURIComponent(f[1]) : '?'; })"""
GORDER = "(v => v == null ? null : JSON.parse(v))(localStorage.getItem('studio.gorder'))"


def _stamp(y, m, d):
    return datetime.datetime(y, m, d, 12, 0, 0, tzinfo=datetime.timezone.utc).timestamp()


def chosen(select):
    return f"(s => s ? s.options[s.selectedIndex].textContent.trim() : null)({select})"


def pick(select, label):
    return f"""(s => {{ if (!s) return false; const o = [...s.options].find(o => o.textContent.trim() === {json.dumps(label)});
        if (!o) return false; s.value = o.value; s.dispatchEvent(new Event('change', {{bubbles: true}})); return true; }})({select})"""


def chip(label):
    return f"""(c => {{ if (!c) return false; c.click(); return true; }})([...document.querySelectorAll('.filters .chip')]
        .find(c => c.textContent.trim() === {json.dumps(label)}))"""


def search(text):
    return f"(i => {{ i.focus(); i.value = {json.dumps(text)}; i.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})({SEARCH})"


CLICK_LINK = f"(e => {{ if (!e) return false; e.click(); return true; }})({LINK}.find({SHOWN}))"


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


def test_ac_2_clear_filters_resets_search_type_and_model_and_keeps_the_sort(box, tmp_path):
    assert chrome() is not None, f"AC-2 needs a browser: {WHY_NOT}"

    async def run(page):
        seen, did = {}, {}
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/gallery"})
        await page.until(f"document.querySelectorAll('#g .tile').length === 3 && !!({SORT}) && !!({MODEL})")

        did["sort Oldest first"] = await page.js(pick(SORT, "Oldest first"))
        await page.until(f"JSON.stringify({TILES}) === {json.dumps(json.dumps(OLDEST))}")
        did["type Pictures"] = await page.js(chip("Pictures"))
        did["model flux"] = await page.js(pick(MODEL, "flux"))
        did["search 0000"] = await page.js(search("0000"))
        await page.until(f"{COUNT} === '2 of 3 items'")
        seen["narrowed"] = await page.js(COUNT)

        did["click Clear filters"] = await page.js(CLICK_LINK)
        await page.until(f"{COUNT} === '3 items'")
        seen["cleared"] = {
            "search": await page.js(f"(i => i ? i.value : null)({SEARCH})"),
            "chips_on": await page.js(CHIP_ON),
            "model": await page.js(chosen(MODEL)),
            "count": await page.js(COUNT),
            "link": await page.js(LINK_SHOWN),
            "sort": await page.js(chosen(SORT)),
            "gorder": await page.js(GORDER),
            "tiles": await page.js(TILES),
        }

        await page.call("Page.reload", {"ignoreCache": True})
        await page.until(f"document.querySelectorAll('#g .tile').length === 3 && document.querySelectorAll('.filters .chip').length > 0")
        await page.until(f"{COUNT} === '3 items'")
        seen["reloaded"] = {"chips_on": await page.js(CHIP_ON), "count": await page.js(COUNT)}
        return seen, did

    (seen, did), errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert all(did.values()), did
    assert seen["narrowed"] == "2 of 3 items", seen
    assert seen["cleared"] == {"search": "", "chips_on": ["All"], "model": "Every model", "count": "3 items", "link": False,
                               "sort": "Oldest first", "gorder": "oldest", "tiles": OLDEST}, seen
    assert seen["reloaded"] == {"chips_on": ["All"], "count": "3 items"}, seen
    assert not errors, errors
