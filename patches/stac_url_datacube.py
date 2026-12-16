"""
Let `data>loadFromStac.yml@150|stac_url` of the packed SDM_maxEnt_multi_STAC workflow also accept a datacube.

With `data>loadFromStac.yml@150|collections_items` set to [], stac_url is read as a static STAC catalog
(as openEO passes a datacube to a string input). loadFromStac@150 is skipped and the GeoTIFF assets of the
catalog items are passed to removeCollinearity instead. Otherwise loadFromStac@150 runs as before.
It is an error to give collections_items for a static catalog, or [] for a STAC API.
The workflow inputs stay the same.

Run after (re)packing the workflow:
    python patches/stac_url_datacube.py
Running it again on an already patched file does nothing.
"""

import json
from pathlib import Path

PACKED = Path(__file__).parent.parent / "workflows-packed/SDM/SDM_maxEnt_multi_STAC.cwl"
RUNNER_IMAGE = "ghcr.io/geo-bon/bon-in-a-box-pipelines/runner-conda-cwl:sha-5f300f2"
TOOL_ID = "#downloadStacCatalog.cwl"
STEP_ID = "#main/downloadDatacube"
LOADER = "#main/data>loadFromStac.yml@150"

# Avoid "$(" and "${": CWL would evaluate them.
DOWNLOAD_SCRIPT = """\
import argparse, json, sys, urllib.parse, urllib.request

parser = argparse.ArgumentParser()
parser.add_argument("--url")
parser.add_argument("--item", action="append", default=[])
args = parser.parse_args()


def get_json(url):
    return json.load(urllib.request.urlopen(url))


if args.url is None:
    sys.exit(0)

if args.item:
    try:
        doc = get_json(args.url)
    except Exception:
        doc = None  # Leave error reporting to loadFromStac.
    if isinstance(doc, dict) and "type" in doc and "conformsTo" not in doc:
        sys.exit("stac_url is a static STAC catalog (e.g. an openEO datacube), not a STAC API. Set collections_items to [] to use it as datacube.")
    sys.exit(0)

tifs = []


def visit(url):
    doc = get_json(url)
    if "conformsTo" in doc:
        sys.exit("collections_items is empty, but stac_url is a STAC API, not a static catalog (e.g. an openEO datacube).")
    if doc.get("type") == "Feature":
        tifs.extend(urllib.parse.urljoin(url, a["href"]) for a in doc["assets"].values() if "tiff" in a.get("type", ""))
    for link in doc.get("links", []):
        if link.get("rel") in ("item", "child"):
            visit(urllib.parse.urljoin(url, link["href"]))


visit(args.url)
if not tifs:
    sys.exit("No GeoTIFF assets found in " + args.url)
for i, href in enumerate(tifs, start=1):
    urllib.request.urlretrieve(href, f"datacube_{i}.tif")
"""


def main():
    doc = json.loads(PACKED.read_text())
    if any(t["id"] == TOOL_ID for t in doc["$graph"]):
        print(f"{PACKED} is already patched")
        return

    doc["$graph"].append(
        {
            "class": "CommandLineTool",
            "label": "Download static STAC catalog",
            "doc": "Downloads the GeoTIFF assets of a static STAC catalog (e.g. an openEO datacube) when no collections_items are given.",
            "requirements": [
                {"dockerPull": RUNNER_IMAGE, "class": "DockerRequirement"},
                {"networkAccess": True, "class": "NetworkAccess"},
            ],
            "baseCommand": ["python3", "-c", DOWNLOAD_SCRIPT],
            "inputs": [
                {"type": ["null", "string"], "inputBinding": {"prefix": "--url"}, "id": f"{TOOL_ID}/stac_url"},
                {
                    "type": ["null", {"type": "array", "items": "string", "inputBinding": {"prefix": "--item"}}],
                    "inputBinding": {},
                    "id": f"{TOOL_ID}/collections_items",
                },
            ],
            "outputs": [
                {
                    "type": {"type": "array", "items": "File"},
                    "outputBinding": {"glob": "datacube_*.tif"},
                    "id": f"{TOOL_ID}/rasters",
                }
            ],
            "id": TOOL_ID,
        }
    )
    main_wf = next(t for t in doc["$graph"] if t["id"] == "#main")
    steps = main_wf["steps"]
    loader = next(s for s in steps if s["id"] == LOADER)
    loader["when"] = "$(inputs.collections_items !== null && inputs.collections_items.length > 0)"
    steps.append(
        {
            "run": TOOL_ID,
            "in": [
                {"source": f"{LOADER}|stac_url", "id": f"{STEP_ID}/stac_url"},
                {"source": f"{LOADER}|collections_items", "id": f"{STEP_ID}/collections_items"},
            ],
            "out": [f"{STEP_ID}/rasters"],
            "id": STEP_ID,
        }
    )
    step = next(s for s in steps if s["id"] == "#main/SDM>removeCollinearity.yml@97")
    rasters = next(i for i in step["in"] if i["id"].endswith("/rasters"))
    rasters["source"].append(f"{STEP_ID}/rasters")
    rasters["pickValue"] = "all_non_null"

    PACKED.write_text(json.dumps(doc, indent=4) + "\n")
    print(f"Patched {PACKED}")


if __name__ == "__main__":
    main()
