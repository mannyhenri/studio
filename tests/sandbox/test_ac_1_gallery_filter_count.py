"""AC-1 (gallery-filter-count-clear): while a search, a type chip or the model filter narrows the Gallery, the count reads
"N of M items" and a Clear filters link shows; with no filter set the count reads "M items" and there is no link.

Three pictures flux_00001_.png, flux_00002_.png, zimage_00001_.png, in headless Chrome with a fresh profile:
  open #/gallery                         -> "3 items", no Clear filters link
  search "00002"                         -> "1 of 3 items", link visible
  empty the search, model "zimage"       -> "1 of 3 items", link visible
  model Every model, type Videos         -> "0 of 3 items", link visible
  type All                               -> "3 items", link hidden

The count is the Gallery's #cnt. The link is the element in the Gallery's .filters row whose text is exactly
"Clear filters"; visible means it takes up room on the page (not display:none, not visibility:hidden), so a link that is
only disabled still counts as shown. This check needs Chrome (or Chromium, Edge, Brave) on the computer; without one it
FAILS rather than skips, so it can't pass without being run."""
import asyncio
import datetime
import json
import os

import pytest
from PIL import Image

from test_screenplay_import import _port, _with_chrome, chrome
from find_chrome import WHY_NOT  # noqa: E402

DATES = {"flux_00001_.png": (2026, 1, 1), "flux_00002_.png": (2026, 6, 1), "zimage_00001_.png": (2026, 12, 1)}

COUNT = "(e => e ? e.textContent.trim() : null)(document.querySelector('#cnt'))"
LINK = """[...document.querySelectorAll('.filters *')].filter(e => e.textContent.trim() === 'Clear filters'
    && ![...e.children].some(c => c.textContent.trim() === 'Clear filters'))"""
LINK_SHOWN = f"""{LINK}.some(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'
    && getComputedStyle(e).display !== 'none')"""
SEARCH = "document.querySelector('.filters input[type=text]')"
MODEL = "[...document.querySelectorAll('.filters select')].find(s => s.options.length && s.options[0].textContent.trim() === 'Every model')"


def _stamp(y, m, d):
    return datetime.datetime(y, m, d, 12, 0, 0, tzinfo=datetime.timezone.utc).timestamp()


def search(text):
    return f"(i => {{ i.focus(); i.value = {json.dumps(text)}; i.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})({SEARCH})"


def model(label):
    return f"""(s => {{ const o = [...s.options].find(o => o.textContent.trim() === {json.dumps(label)}); if (!o) return false;
        s.value = o.value; s.dispatchEvent(new Event('change', {{bubbles: true}})); return true; }})({MODEL})"""


def chip(label):
    return f"""(c => {{ if (!c) return false; c.click(); return true; }})([...document.querySelectorAll('.filters .chip')]
        .find(c => c.textContent.trim() === {json.dumps(label)}))"""


def count_is(text):
    return f"{COUNT} === {json.dumps(text)}"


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


def test_ac_1_the_count_says_n_of_m_and_the_link_shows_while_a_filter_narrows(box, tmp_path):
    assert chrome() is not None, f"AC-1 needs a browser: {WHY_NOT}"

    async def state(page, name, seen, want):
        await page.until(count_is(want))
        seen[name] = {"count": await page.js(COUNT), "link": await page.js(LINK_SHOWN)}

    async def run(page):
        seen, did = {}, {}
        await page.call("Page.navigate", {"url": f"{box.url}/studio/#/gallery"})
        await page.until("document.querySelectorAll('#g .tile').length === 3")
        await state(page, "open", seen, "3 items")

        did["search 00002"] = await page.js(search("00002"))
        await state(page, "search", seen, "1 of 3 items")

        did["empty the search"] = await page.js(search(""))
        did["model zimage"] = await page.js(model("zimage"))
        await state(page, "model", seen, "1 of 3 items")

        did["model Every model"] = await page.js(model("Every model"))
        did["type Videos"] = await page.js(chip("Videos"))
        await state(page, "videos", seen, "0 of 3 items")

        did["type All"] = await page.js(chip("All"))
        await state(page, "all", seen, "3 items")
        return seen, did

    (seen, did), errors = asyncio.run(_with_chrome(chrome(), _port(), str(tmp_path / "chrome"), run))
    assert all(did.values()), did
    assert seen["open"] == {"count": "3 items", "link": False}, seen
    assert seen["search"] == {"count": "1 of 3 items", "link": True}, seen
    assert seen["model"] == {"count": "1 of 3 items", "link": True}, seen
    assert seen["videos"] == {"count": "0 of 3 items", "link": True}, seen
    assert seen["all"] == {"count": "3 items", "link": False}, seen
    assert not errors, errors
