"""Family Catalogue Lab v0.2.0: exact-ID collections + live TV discovery.

The existing Actions workflow stages catalog/ and catalog-status.json.
In Actions only, also stage the manifest after all catalogues validate.
No tokens, viewing data or stream URLs.
"""
from datetime import date, datetime, timedelta, timezone
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/catalogues.json").read_text())
API = "https://api.tvmaze.com"
VERSION = "0.2.0"
IMDB = re.compile(r"^tt\d{7,10}$")
MIN = 4
# Each seed is (IMDb title ID, display title, original premiere year).
# IDs individually checked against public title pages.
EXTRA_FAVOURITES = [
    ("tt31777630", "Bro's in Control", 2022),
    ("tt0206512", "SpongeBob SquarePants", 1999),
    ("tt12915960", "The Patrick Star Show", 2021),
    ("tt10436284", "Kamp Koral: SpongeBob's Under Years", 2021),
    ("tt0760437", "Ben 10", 2005),
    ("tt0088509", "Dragon Ball", 1986),
]
DRAGON = [
    ("tt0088509", "Dragon Ball", 1986),
    ("tt0121220", "Dragon Ball Z", 1989),
    ("tt0139774", "Dragon Ball GT", 1996),
    ("tt1409055", "Dragon Ball Z Kai", 2009),
    ("tt4644488", "Dragon Ball Super", 2015),
    ("tt29485149", "Dragon Ball Daima", 2024),
]
# The decade shelves reflect the Italian childhood-TV era, not a claim
# that every show premiered in Italy in precisely that decade.
ANIME80 = [
    ("tt0270761", "Candy Candy", 1976),
    ("tt10399630", "Captain Tsubasa (Holly e Benji)", 1983),
    ("tt0294007", "Attacker You! (Mila e Shiro)", 1984),
    ("tt0131160", "Cat's Eye (Occhi di gatto)", 1983),
    ("tt0288987", "Magical Angel Creamy Mami", 1983),
    ("tt0092386", "Kimagure Orange Road (È quasi magia Johnny)", 1987),
    ("tt0161952", "Saint Seiya (I Cavalieri dello zodiaco)", 1986),
    ("tt0091211", "Fist of the North Star (Ken il guerriero)", 1984),
    ("tt0088509", "Dragon Ball", 1986),
]
ANIME90 = [
    ("tt0108911", "Sailor Moon", 1992),
    ("tt0168366", "Pokémon", 1997),
    ("tt0211145", "Digimon Adventure", 1999),
    ("tt0965547", "Slam Dunk", 1993),
    ("tt0131179", "Detective Conan", 1996),
    ("tt0221735", "Cardcaptor Sakura", 1998),
    ("tt0112057", "Magic Knight Rayearth", 1994),
    ("tt0121220", "Dragon Ball Z", 1989),
    ("tt0139774", "Dragon Ball GT", 1996),
]
WEST80 = [
    ("tt0081933", "The Smurfs (I Puffi)", 1981),
    ("tt0092345", "DuckTales", 1987),
    ("tt0131613", "Teenage Mutant Ninja Turtles", 1987),
    ("tt0088500", "Count Duckula (Conte Dacula)", 1988),
    ("tt0284735", "Once Upon a Time... Life (Siamo fatti così)", 1987),
]
WEST90 = [
    ("tt0105941", "Animaniacs", 1993),
    ("tt0101076", "Darkwing Duck", 1991),
    ("tt0179552", "The Adventures of Tintin", 1991),
    ("tt0108783", "Gargoyles", 1994),
]
BEN_MOVIES = [
    ("tt1146431", "Ben 10: Secret of the Omnitrix", 2007),
    ("tt1037011", "Ben 10: Race Against Time", 2007),
    ("tt1327701", "Ben 10: Alien Swarm", 2009),
    ("tt2290147", "Ben 10: Destroy All Aliens", 2012),
    ("tt13186528", "Ben 10 vs. the Universe: The Movie", 2020),
]
SPONGE_MOVIES = [
    ("tt0345950", "The SpongeBob SquarePants Movie", 2004),
    ("tt2279373", "The SpongeBob Movie: Sponge Out of Water", 2015),
    ("tt4823776", "The SpongeBob Movie: Sponge on the Run", 2020),
    ("tt23063732", "Saving Bikini Bottom: The Sandy Cheeks Movie", 2024),
    ("tt32560777", "Plankton: The Movie", 2025),
    ("tt23572848", "The SpongeBob Movie: Search for SquarePants", 2025),
]
DRAGON_MOVIES = [
    ("tt0142251", "Dragon Ball: Curse of the Blood Rubies", 1986),
    ("tt0142249", "Dragon Ball: Sleeping Princess in Devil's Castle", 1987),
    ("tt0142248", "Dragon Ball: Mystical Adventure", 1988),
    ("tt0142235", "Dragon Ball Z: Dead Zone", 1989),
    ("tt0142240", "Dragon Ball Z: The World's Strongest", 1990),
    ("tt0265161", "Dragon Ball Z: The Tree of Might", 1990),
    ("tt0142245", "Dragon Ball Z: Bardock - The Father of Goku", 1990),
    ("tt0142244", "Dragon Ball Z: Lord Slug", 1991),
    ("tt1125254", "Dragon Ball Z: Cooler's Revenge", 1991),
    ("tt0142237", "Dragon Ball Z: The Return of Cooler", 1992),
    ("tt0142241", "Dragon Ball Z: Super Android 13!", 1992),
    ("tt0142242", "Dragon Ball Z: Broly - The Legendary Super Saiyan", 1993),
    ("tt0142247", "Dragon Ball Z: The History of Trunks", 1993),
    ("tt0142238", "Dragon Ball Z: Bojack Unbound", 1993),
    ("tt0142239", "Dragon Ball Z: Broly - Second Coming", 1994),
    ("tt0142234", "Dragon Ball Z: Bio-Broly", 1994),
    ("tt0142236", "Dragon Ball Z: Fusion Reborn", 1995),
    ("tt0142243", "Dragon Ball Z: Wrath of the Dragon", 1995),
    ("tt0142250", "Dragon Ball: The Path to Power", 1996),
    ("tt2263944", "Dragon Ball Z: Battle of Gods", 2013),
    ("tt4069144", "Dragon Ball Z: Resurrection 'F'", 2015),
    ("tt7961060", "Dragon Ball Super: Broly", 2018),
    ("tt14614892", "Dragon Ball Super: Super Hero", 2022),
]
def seeds(key):
    return [(x["imdb"], x["name"], int(x["year"])) for x in CFG[key]]

# Fixed membership is deliberate for nostalgia and favourites. The add-on
# uses metadata-only title identifiers so Strand fetches full title pages.
SPECS = [
    ("series", "family-favourites", "Family Favourites", seeds("favourites") + EXTRA_FAVOURITES),
    ("series", "ben10", "Ben 10 Series", seeds("ben10")),
    ("series", "dragon-ball-series", "Dragon Ball Series", DRAGON),
    ("movie", "ben10-movies", "Ben 10 Movies & Specials", BEN_MOVIES),
    ("movie", "spongebob-movies", "SpongeBob Movies", SPONGE_MOVIES),
    ("movie", "dragon-ball-movies", "Dragon Ball Movies & Specials", DRAGON_MOVIES),
    ("series", "retro-japan-80s", "Italian TV Memories: Anime 80s", ANIME80),
    ("series", "retro-japan-90s", "Italian TV Memories: Anime 90s", ANIME90),
    ("series", "retro-west-80s", "Italian TV Memories: Cartoons 80s", WEST80),
    ("series", "retro-west-90s", "Italian TV Memories: Cartoons 90s", WEST90),
]
DYNAMIC = ("series", "family-coming-episodes", "Family TV: Episodes Coming Soon")
CACHE = {}
def read(path, default):
    try:
        return json.loads((ROOT / path).read_text())
    except FileNotFoundError:
        return default

def fetch(path, query=None):
    key = path + ("?" + urlencode(query) if query else "")
    if key in CACHE:
        return CACHE[key]
    for delay in (0.6, 4, 12):
        time.sleep(delay)
        try:
            request = Request(API + key, headers={"User-Agent":"FamilyCatalogueLab/0.2", "Accept":"application/json"})
            with urlopen(request, timeout=25) as response:
                result = json.load(response)
            CACHE[key] = result
            return result
        except HTTPError as e:
            if e.code == 404:
                CACHE[key] = None
                return None
            if e.code != 429 and e.code < 500:
                raise
            last = e
        except (URLError, TimeoutError) as e:
            last = e
    raise RuntimeError("TVmaze request failed: " + key) from last

def base_meta(seed, media):
    imdb, name, year = seed
    return {"id":imdb, "type":media, "name":name, "posterShape":"poster",
            "poster":f"https://images.metahub.space/poster/medium/{imdb}/img",
            "releaseInfo":str(year)}

def from_show(show, seed=None):
    imdb = (show.get("externals") or {}).get("imdb")
    if not imdb or not IMDB.fullmatch(imdb):
        return None
    if seed and imdb != seed[0]:
        return None
    premiered = (show.get("premiered") or "")[:4]
    if seed and premiered and abs(int(premiered)-seed[2]) > 1:
        # Never let a different edition take the place of the verified seed.
        return None
    if not seed and not premiered:
        return None
    m = base_meta(seed or (imdb, show["name"], int(premiered)), "series")
    poster = (show.get("image") or {}).get("medium")
    if poster and poster.startswith("https://"):
        m["poster"] = poster
    if premiered:
        m["releaseInfo"] = premiered + "-" + (show.get("ended") or "")[:4]
    if show.get("url"):
        m["links"] = [{"name":"TVmaze","category":"Source","url":show["url"]}]
    return m

def path_for(media, key):
    return f"catalog/{media}/{key}.json"

def previous(media,key):
    return read(path_for(media,key),{}).get("metas",[])

def validate(items, media):
    if len(items) < MIN:
        raise ValueError("Sparse catalogue")
    if len(set(m["id"] for m in items)) != len(items):
        raise ValueError("Duplicate IDs")
    if not all(m["type"]==media and IMDB.fullmatch(m["id"]) and
               m["poster"].startswith("https://") and str(m["name"]).strip()
               for m in items):
        raise ValueError("Invalid catalogue item")

def fixed(media,key,entries,offline):
    old = {m["id"]:m for m in previous(media,key)}
    items = []
    for s in entries:
        if media == "movie" or offline:
            m = old.get(s[0]) or base_meta(s,media)
        else:
            show = fetch("/lookup/shows", {"imdb":s[0]})
            m = (from_show(show,s) if show else None) or old.get(s[0]) or base_meta(s,media)
        items.append(m)
    if not offline and key in ("ben10","dragon-ball-series"):
        query = "Ben 10" if key=="ben10" else "Dragon Ball"
        regex = re.compile(r"^ben\s*10\b" if key=="ben10" else r"^dragon\s*ball\b", re.I)
        known = {m["id"] for m in items}
        for hit in fetch("/search/shows",{"q":query}) or []:
            show = hit["show"]
            if show.get("type") != "Animation" or not regex.match(show.get("name","")):
                continue
            m = from_show(show)
            if m and m["id"] not in known:
                known.add(m["id"])
                items.append(m)
    return items

def expand_movies():
    """Find released films linked to a verified seed's Wikidata film series.
    Fixed seeds remain the floor even if links or the query service are absent.
    """
    groups = {"ben10-movies": BEN_MOVIES, "spongebob-movies": SPONGE_MOVIES,
              "dragon-ball-movies": DRAGON_MOVIES}
    seed_groups = {s[0]: key for key, seeds_ in groups.items() for s in seeds_}
    values = " ".join(json.dumps(i) for i in seed_groups)
    query = (
        "SELECT DISTINCT ?seedId ?id ?filmLabel ?release WHERE { "
        "VALUES ?seedId { " + values + " } "
        "?seed wdt:P345 ?seedId; wdt:P179 ?franchise. "
        "?film wdt:P179 ?franchise; wdt:P345 ?id; wdt:P31/wdt:P279* wd:Q11424; wdt:P577 ?release. "
        "FILTER(?release <= NOW()) "
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } } LIMIT 500'
    )
    request = Request("https://query.wikidata.org/sparql?" + urlencode({"query":query,"format":"json"}),
                      headers={"User-Agent":"FamilyCatalogueLab/0.2 (metadata-only; github.com/afaroni/strand-catalogues)",
                               "Accept":"application/sparql-results+json"})
    with urlopen(request,timeout=35) as response:
        rows = json.load(response)["results"]["bindings"]
    # No fuzzy title guesses: require explicit series relationship and
    # recognisable English franchise title; skip unrelated works and undated items.
    patterns = {"ben10-movies":r"^ben\s*10\b",
                "spongebob-movies":r"^(?:the\s+)?spongebob\b|^saving bikini bottom\b|^plankton:\s*the movie\b",
                "dragon-ball-movies":r"^dragon\s*ball\b"}
    known = {key:{s[0] for s in entries} for key,entries in groups.items()}
    out = {key:{} for key in groups}
    for row in rows:
        key = seed_groups.get(row.get("seedId",{}).get("value"))
        imdb = row.get("id",{}).get("value","")
        name = row.get("filmLabel",{}).get("value","")
        year = row.get("release",{}).get("value","")[:4]
        if not key or not IMDB.fullmatch(imdb) or not year.isdigit() or not re.search(patterns[key],name,re.I):
            continue
        if imdb in known[key]:
            continue
        m = base_meta((imdb,name,int(year)),"movie")
        prior = out[key].get(imdb)
        if prior is None or m["releaseInfo"] < prior["releaseInfo"]:
            out[key][imdb] = m
    return {key:sorted(items.values(),key=lambda m:(m["releaseInfo"],m["name"])) for key,items in out.items()}

def coming_episodes():
    # New episodes of existing family/kids programmes, unlike Shipflix new
    # series release-date rows. UK/US schedules + global web releases.
    # This is a schedule, not a streaming availability or age rating claim.
    found = {}
    today = datetime.now(timezone.utc).date()
    for offset in range(7):
        day = (today + timedelta(days=offset)).isoformat()
        for source, params in [
            ("/schedule", {"country":"GB","date":day}),
            ("/schedule", {"country":"US","date":day}),
            ("/schedule/web", {"date":day}),
        ]:
            for ep in fetch(source, params) or []:
                show = ep.get("show") or (ep.get("_embedded") or {}).get("show") or {}
                genres = set(show.get("genres") or [])
                if not genres.intersection({"Children", "Family"}):
                    continue
                if genres.intersection({"Adult","Horror","Crime"}):
                    continue
                if show.get("type") not in {"Animation","Scripted","Reality","Game Show","Variety"}:
                    continue
                if (show.get("premiered") or "9999") >= today.isoformat():
                    continue
                m = from_show(show)
                if m and m["id"] not in found:
                    found[m["id"]] = (day, m)
    return [m for day,m in sorted(found.values(),key=lambda x:(x[0],x[1]["name"].casefold()))][:40]

def write(path, obj):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n")
    tmp.replace(p)

def main(offline=False):
    results = {}
    for media,key,name,entries in SPECS:
        items = fixed(media,key,entries,offline)
        validate(items,media)
        results[(media,key,name)] = items
    movie_status = "not queried (offline)"
    if not offline:
        try:
            expansion = expand_movies()
            for (media,key,name), items in results.items():
                if key in expansion:
                    existing = {m["id"] for m in items}
                    items.extend(m for m in expansion[key] if m["id"] not in existing)
                    validate(items,media)
            movie_status = "Wikidata franchise links checked"
        except (OSError, ValueError, KeyError, RuntimeError) as e:
            # Optional expansion must not take working curated rows offline.
            movie_status = "Wikidata unavailable; verified seeds and prior additions retained: " + str(e)
            for (media,key,name), items in results.items():
                if media=="movie":
                    known = {m["id"] for m in items}
                    items.extend(m for m in previous(media,key) if m["id"] not in known)
                    validate(items,media)
    media,key,name = DYNAMIC
    status = "not queried (offline)"
    if not offline:
        try:
            items = coming_episodes()
            if len(items) >= MIN:
                validate(items,media)
                results[DYNAMIC] = items
                status = "live"
            else:
                status = f"not published: only {len(items)} eligible shows this week"
        except (RuntimeError, HTTPError, ValueError) as e:
            status = f"upstream error: {e}"
    # If schedule data is short or unavailable, omit it from the new manifest
    # rather than returning an empty or stale 'coming soon' row.
    # Keep the old file readable for people who already added the row.
    old = previous(media,key)
    if DYNAMIC not in results and len(old) >= MIN:
        results[DYNAMIC] = old
        status += "; previous shelf retained, may be stale"
    manifest = read("manifest.json",{})
    manifest.update({"id":"org.familycatalogues.prototype","version":VERSION,
        "name":"Family Catalogue Lab",
        "description":"Metadata-only family franchises, curated retro TV, and live TV discovery. TVmaze (CC BY-SA), Wikidata (CC0).",
        "resources":["catalog"],"types":["series","movie"],"idPrefixes":["tt"],
        "catalogs":[{"type":media,"id":key,"name":name} for media,key,name in results]})
    # Validate every result before writing; manifest written last.
    for (media,key,name),items in results.items():
        write(path_for(media,key),{"metas":items})
    write("manifest.json",manifest)
    write("catalog-status.json",{"version":VERSION,"last_success_utc":datetime.now(timezone.utc).isoformat() if not offline else None,
        "mode":"offline verified-ID seed snapshot" if offline else "live TVmaze",
        "counts":{key:len(items) for (_,key,_),items in results.items()},
        "discovery_status":status,"movie_discovery_status":movie_status,"sources":["https://www.tvmaze.com/api","https://query.wikidata.org/"],"licence":"CC BY-SA for TVmaze data; CC0 for Wikidata facts"})
    if os.environ.get("GITHUB_ACTIONS") == "true" and not offline:
        # The existing workflow will commit this with generated catalogue files.
        subprocess.run(["git","add","manifest.json"],cwd=ROOT,check=True)
    print(json.dumps({"counts":{k:len(v) for (_,k,_),v in results.items()},"discovery":status,"movie_discovery":movie_status},indent=2))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline",action="store_true",help="Build only verified-ID seeds; no API traffic.")
    main(p.parse_args().offline)
