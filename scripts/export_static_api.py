"""Dump every API response to static JSON so the dashboard can be served without a server.

Drives the real FastAPI app in-process with Starlette's TestClient, so what lands on disk
is byte-for-byte what the live API returns -- not a reimplementation of the queries that
could drift from it.

    npm --prefix frontend run build
    python3 scripts/export_static_api.py --out frontend/dist/api

The result is a snapshot. It carries manifest.json with the generation date, the git commit
and the row counts behind it, and the dashboard shows that provenance rather than presenting
stale numbers as live ones.

Ten of the twelve endpoints take no parameters and export one-to-one. /api/foods is
parameterised by nutrient, so one file per nutrient is written at the endpoint's maximum
limit and the dashboard filters within it client-side -- which is narrower than the live
server-side ILIKE scan over all 7,730 foods, and is stated in the manifest.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from api.main import app

#: Endpoints that take no parameters: exported one file each.
PLAIN = [
    "/api/overview", "/api/effects", "/api/trials", "/api/design-gradient",
    "/api/robustness", "/api/molecular", "/api/replication", "/api/grades",
    "/api/nutrients", "/api/population", "/api/nutrient-outcomes",
]

#: Must match NUTRIENTS in frontend/src/pages/Foods.tsx.
NUTRIENTS = ["EPA", "DHA", "ALA", "LA", "AA", "SFA", "MUFA", "PUFA",
             "VIT_C", "VIT_E", "BETA_CAROTENE", "LYCOPENE", "LUTEIN", "SELENIUM"]

#: The endpoint's own ceiling (Query(le=200)), so the static slice is as deep as it allows.
FOODS_LIMIT = 200
COMBINED_LIMIT = 12


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def write(path: pathlib.Path, payload: object) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, separators=(",", ":"))
    path.write_text(body)
    return len(body)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="frontend/dist/api",
                    help="directory to write the JSON into (default: frontend/dist/api)")
    a = ap.parse_args()
    out = pathlib.Path(a.out)

    client = TestClient(app)
    total = 0
    written: dict[str, int] = {}
    failed: dict[str, str] = {}

    def grab(url: str, name: str) -> object | None:
        nonlocal total
        r = client.get(url)
        if r.status_code != 200:
            # A missing generated report answers 503. Record it and keep going rather than
            # writing a file that looks like data.
            detail = r.json().get("detail", r.text) if r.content else r.reason_phrase
            failed[name] = f"{r.status_code}: {detail}"
            print(f"  SKIP {name}  {r.status_code}", file=sys.stderr)
            return None
        size = write(out / name, r.json())
        written[name] = size
        total += size
        print(f"  {name:34s} {size:>9,d} bytes", file=sys.stderr)
        return r.json()

    print(f"exporting {len(PLAIN)} plain endpoints", file=sys.stderr)
    overview = None
    for path in PLAIN:
        payload = grab(path, path.removeprefix("/api/") + ".json")
        if path == "/api/overview":
            overview = payload

    print(f"exporting foods for {len(NUTRIENTS)} nutrients", file=sys.stderr)
    for nutrient in NUTRIENTS:
        grab(f"/api/foods?nutrient={nutrient}&limit={FOODS_LIMIT}",
             f"foods-{nutrient}.json")
    grab(f"/api/foods/combined?limit={COMBINED_LIMIT}", "foods-combined.json")

    # A single-page app served from a static host needs every unknown path to return
    # index.html, or a deep link like /synthesis 404s on first load while in-app navigation
    # to the same route works -- a failure that only shows up after publishing. Netlify and
    # Cloudflare Pages both read _redirects; the file is harmless anywhere else.
    redirects = out.parent / "_redirects"
    redirects.parent.mkdir(parents=True, exist_ok=True)
    redirects.write_text("/*    /index.html   200\n")
    print(f"  {'_redirects':34s} {'SPA fallback':>9s}", file=sys.stderr)

    manifest = {
        "generated": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "commit": git_commit(),
        "files": len(written),
        "bytes": total,
        "foods_limit": FOODS_LIMIT,
        "evidence": {k: overview.get(k) for k in ("trials", "participants", "publications")
                     if isinstance(overview, dict)} if isinstance(overview, dict) else {},
        "caveats": [
            "A snapshot: these files are the API's answers at the generation time above, "
            "not live queries.",
            f"Food search is client-side over the top {FOODS_LIMIT} foods per nutrient. The "
            "live API searches all 7,730 foods server-side, so the static build can miss a "
            "food the live one would find.",
        ],
        "unavailable": failed,
    }
    write(out / "manifest.json", manifest)
    print(f"\n{len(written)} files, {total:,} bytes into {out}", file=sys.stderr)
    if failed:
        print(f"{len(failed)} endpoint(s) unavailable: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
