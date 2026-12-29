# Family Catalogue Lab

Experimental, metadata-only add-on for testing direct TV series cards in Strand. This is not an official Strand or Shipflix project. No streams, accounts, credentials, or personal viewing data.

## First two catalogues

* **Family Favourites**: five deliberately selected exact IMDb IDs. Membership is curated; metadata is refreshed daily. This is not an automatically expanding recommendation list.
* **Ben 10 Series**: five verified core series plus matching new animated series found through TVmaze each refresh. Search is title-based, not a guarantee of complete franchise coverage. Movies are not yet included.

## Installation (after publication)

Use the raw manifest URL on the main branch: `https://raw.githubusercontent.com/afaroni/strand-catalogues/main/manifest.json`. Install on a disposable test profile first. Add the two catalogues as shelves, verify direct show pages and seasons, and confirm artwork. Raw hosting and Strand compatibility are still to be tested. GitHub Pages is an alternative if raw hosting is unsuitable.

## How updates work

`config/catalogues.json` holds exact ID seeds. `scripts/refresh.py` obtains current TV metadata, validates IDs and counts, and regenerates JSON. The workflow in `.github/workflows/refresh.yml` runs daily or manually using GitHub Actions. No Mac needs to be running. `catalog-status.json` appears only after a successful refresh. On failures the previous catalogue remains available.

Go to Actions → Refresh catalogue metadata → Run workflow to test manually. Do not store API keys in this public repository. A future TMDB integration should use an Actions secret.

Metadata via [TVmaze](https://www.tvmaze.com/api) under [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/); generated catalogue data is made available under that licence. Poster URLs point to external artwork sources; artwork is not copied into this repository. Seed identifiers verified on IMDb. No endorsement is implied.

## Scope

This is complementary to native dynamic shelves, not a replacement for Shipflix or Kaptain. For future folder artwork use a distinct cover and a text-free high-resolution background; don't stretch a text-bearing cover into a hero backdrop.
