"""AC-1 (gallery-sort-order): GET /studio/api/gallery?order=oldest returns the oldest files of the whole output folder first,
sorted BEFORE the limit is applied; without order it returns newest first, as today.

Three pictures in the sandbox's output folder, made on 2026-01-01, 2026-06-01 and 2026-12-01 (file modified time):
  ?order=oldest&limit=2             -> a.png, b.png
  ?limit=2                          -> c.png, b.png
  ?order=oldest&kind=image&limit=3  -> a.png, b.png, c.png"""
import datetime
import os

import pytest
from PIL import Image

DATES = {"a.png": (2026, 1, 1), "b.png": (2026, 6, 1), "c.png": (2026, 12, 1)}


def _stamp(y, m, d):
    return datetime.datetime(y, m, d, 12, 0, 0, tzinfo=datetime.timezone.utc).timestamp()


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


def names(box, query):
    items = box.get("/studio/api/gallery" + query)
    return [i["filename"] for i in items]


def test_ac_1_oldest_first_is_sorted_before_the_limit(box):
    assert names(box, "?order=oldest&limit=2") == ["a.png", "b.png"]


def test_ac_1_without_order_it_stays_newest_first(box):
    assert names(box, "?limit=2") == ["c.png", "b.png"]


def test_ac_1_order_works_with_the_kind_filter(box):
    assert names(box, "?order=oldest&kind=image&limit=3") == ["a.png", "b.png", "c.png"]
