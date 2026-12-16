"""
Make `data>loadFromStac.yml@150|stac_url` of the packed SDM_maxEnt_multi_STAC workflow a datacube input.

It takes STAC item URLs (openEO passes a datacube to a string[] input like that). Their GeoTIFF assets are
downloaded instead of running loadFromStac@150, and passed to removeCollinearity after the loadFromStac@144 rasters.

Run after (re)packing the workflow:
    python patches/stac_url_datacube.py
Running it again on an already patched file does nothing.
"""

import json
from pathlib import Path

PACKED = Path(__file__).parent.parent / "workflows-packed/SDM/SDM_maxEnt_multi_STAC.cwl"
RUNNER_IMAGE = "ghcr.io/geo-bon/bon-in-a-box-pipelines/runner-conda-cwl:sha-5f300f2"
TOOL_ID = "#downloadStacItems.cwl"
STEP_ID = "#main/downloadDatacube"
LOADER = "#main/data>loadFromStac.yml@150"
STRING_ARRAY = {"type": "array", "items": "string"}

# Avoid "$(" and "${": CWL would evaluate them.
DOWNLOAD_SCRIPT = """\
import json, sys, urllib.parse, urllib.request
i = 0
for url in sys.argv[1:]:
    item = json.load(urllib.request.urlopen(url))
    for asset in item["assets"].values():
        if "tiff" in asset.get("type", ""):
            i += 1
            urllib.request.urlretrieve(urllib.parse.urljoin(url, asset["href"]), f"datacube_{i}.tif")
"""


def main():
    doc = json.loads(PACKED.read_text())
    if any(t["id"] == TOOL_ID for t in doc["$graph"]):
        print(f"{PACKED} is already patched")
        return

    doc["$graph"].append(
        {
            "class": "CommandLineTool",
            "label": "Download STAC items",
            "doc": "Downloads the GeoTIFF assets of the given STAC items (e.g. an openEO datacube).",
            "requirements": [
                {"dockerPull": RUNNER_IMAGE, "class": "DockerRequirement"},
                {"networkAccess": True, "class": "NetworkAccess"},
            ],
            "baseCommand": ["python3", "-c", DOWNLOAD_SCRIPT],
            "inputs": [{"type": STRING_ARRAY, "inputBinding": {"position": 1}, "id": f"{TOOL_ID}/urls"}],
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

    main_wf["inputs"] = [i for i in main_wf["inputs"] if i["id"] != f"{LOADER}|collections_items"]
    stac_url = next(i for i in main_wf["inputs"] if i["id"] == f"{LOADER}|stac_url")
    stac_url.clear()
    stac_url.update(
        {
            "type": STRING_ARRAY,
            "label": "Datacube",
            "doc": "STAC item URLs of extra predictor rasters, e.g. an openEO datacube.",
            "id": f"{LOADER}|stac_url",
        }
    )

    steps = [s for s in main_wf["steps"] if s["id"] != LOADER]
    steps.append(
        {
            "run": TOOL_ID,
            "in": [{"source": f"{LOADER}|stac_url", "id": f"{STEP_ID}/urls"}],
            "out": [f"{STEP_ID}/rasters"],
            "id": STEP_ID,
        }
    )
    main_wf["steps"] = steps
    step = next(s for s in steps if s["id"] == "#main/SDM>removeCollinearity.yml@97")
    rasters = next(i for i in step["in"] if i["id"].endswith("/rasters"))
    # removeCollinearity aligns all rasters to the first one, so keep the STAC rasters first.
    rasters["source"] = [s for s in rasters["source"] if s != f"{LOADER}/rasters_out"] + [f"{STEP_ID}/rasters"]

    PACKED.write_text(json.dumps(doc, indent=4) + "\n")
    print(f"Patched {PACKED}")


if __name__ == "__main__":
    main()
