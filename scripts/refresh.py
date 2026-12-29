"""Refresh the lab catalogues; never overwrite them on upstream failure."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/catalogues.json").read_text())
API = "https://api.tvmaze.com"
IMDB = re.compile(r"^tt\d{7,10}$")
FRANCHISE = re.compile(r"^ben\s*10\b", re.I)

def fetch(path):
    for delay in (0, 3, 10):
        time.sleep(delay)
        try:
            request = Request(API + path, headers={"User-Agent":"FamilyCatalogueLab/0.1", "Accept":"application/json"})
            with urlopen(request, timeout=25) as response:
                return json.load(response)
        except HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
            last = e
        except (URLError, TimeoutError) as e:
            last = e
    raise RuntimeError("TVmaze request failed") from last

def item(show, seed=None):
    ext = (show.get("externals") or {}).get("imdb")
    imdb = seed["imdb"] if seed else ext
    if not imdb or not IMDB.fullmatch(imdb):
        return None
    if ext and seed and ext != imdb:
        raise ValueError("IMDb mismatch on " + seed["name"])
    year = (show.get("premiered") or "")[:4] or (seed["year"] if seed else "")
    if seed and year != seed["year"]:
        raise ValueError("Year mismatch on " + seed["name"])
    end = (show.get("ended") or "")[:4]
    poster = (show.get("image") or {}).get("medium") or f"https://images.metahub.space/poster/medium/{imdb}/img"
    out = {"id":imdb, "type":"series", "name":seed["name"] if seed else show["name"],
           "poster":poster, "posterShape":"poster", "releaseInfo":year + "-" + end}
    if show.get("url"):
        out["links"] = [{"name":"TVmaze","category":"Source","url":show["url"]}]
    return out

def validate(metas):
    assert len(metas) >= 4, "Refusing to publish a sparse row"
    assert len({m["id"] for m in metas}) == len(metas), "Duplicate IDs"
    assert all(m["type"] == "series" and IMDB.fullmatch(m["id"]) and m["poster"].startswith("https://") for m in metas)

def write(path, obj):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")

def main():
    favourites = [item(fetch("/shows/" + str(s["tvmaze"])), s) for s in CFG["favourites"]]
    known = {s["imdb"]: s for s in CFG["ben10"]}
    results = fetch("/search/shows?q=Ben%2010")
    new = {}
    for result in results:
        show = result["show"]
        imdb = (show.get("externals") or {}).get("imdb")
        if show.get("type") != "Animation" or not FRANCHISE.match(show.get("name","")):
            continue
        meta = item(show, known.get(imdb))
        if meta:
            new[meta["id"]] = meta
    if not (set(new) & set(known)):
        raise ValueError('Search returned no verified core series; refusing to publish.')
    # Preserve the five verified core series even if a search result disappears.
    prev = json.loads((ROOT/"catalog/series/ben10.json").read_text())["metas"]
    for m in prev:
        if m["id"] in known and m["id"] not in new:
            new[m["id"]] = m
    ben10 = sorted(new.values(), key=lambda m: (m.get("releaseInfo","9999"),m["id"]))
    validate(favourites)
    validate(ben10)
    write("catalog/series/family-favourites.json", {"metas":favourites})
    write("catalog/series/ben10.json", {"metas":ben10})
    write("catalog-status.json", {"last_success_utc":datetime.now(timezone.utc).isoformat(),
        "counts":{"family-favourites":len(favourites),"ben10":len(ben10)},
        "source":"https://www.tvmaze.com/api", "licence":"CC BY-SA"})
    print(f"Refreshed {len(favourites)} favourites and {len(ben10)} Ben 10 series.")

if __name__ == "__main__":
    main()
