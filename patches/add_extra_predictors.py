"""
Add an optional `extra_predictors` input to the packed SDM_maxEnt_multi_STAC workflow.

It takes STAC item URLs (openEO passes a datacube to a string[] input like that),
downloads their GeoTIFF assets and adds them to the removeCollinearity rasters.

Run after (re)packing the workflow:
    python patches/add_extra_predictors.py
Running it again on an already patched file does nothing.
"""

import json
from pathlib import Path

PACKED = Path(__file__).parent.parent / "workflows-packed/SDM/SDM_maxEnt_multi_STAC.cwl"
RUNNER_IMAGE = "ghcr.io/geo-bon/bon-in-a-box-pipelines/runner-conda-cwl:sha-5f300f2"
TOOL_ID = "#downloadExtraPredictors.cwl"
OPTIONAL_STRING_ARRAY = ["null", {"type": "array", "items": "string"}]

# Avoid "$(" and "${": CWL would evaluate them.
DOWNLOAD_SCRIPT = """\
import json, sys, urllib.parse, urllib.request
i = 0
for url in sys.argv[1:]:
    item = json.load(urllib.request.urlopen(url))
    for asset in item["assets"].values():
        if "tiff" in asset.get("type", ""):
            i += 1
            urllib.request.urlretrieve(urllib.parse.urljoin(url, asset["href"]), f"extra_predictor_{i}.tif")
"""


def main():
    doc = json.loads(PACKED.read_text())
    if any(t["id"] == TOOL_ID for t in doc["$graph"]):
        print(f"{PACKED} is already patched")
        return

    doc["$graph"].append(
        {
            "class": "CommandLineTool",
            "label": "Download extra predictors",
            "doc": "Downloads the GeoTIFF assets of the given STAC items (e.g. openEO datacubes).",
            "requirements": [
                {"dockerPull": RUNNER_IMAGE, "class": "DockerRequirement"},
                {"networkAccess": True, "class": "NetworkAccess"},
            ],
            "baseCommand": ["python3", "-c", DOWNLOAD_SCRIPT],
            "inputs": [
                {"type": OPTIONAL_STRING_ARRAY, "inputBinding": {"position": 1}, "id": f"{TOOL_ID}/urls"}
            ],
            "outputs": [
                {
                    "type": {"type": "array", "items": "File"},
                    "outputBinding": {"glob": "extra_predictor_*.tif"},
                    "id": f"{TOOL_ID}/rasters",
                }
            ],
            "id": TOOL_ID,
        }
    )
    main_wf = next(t for t in doc["$graph"] if t["id"] == "#main")
    main_wf["inputs"].append(
        {
            "type": OPTIONAL_STRING_ARRAY,
            "doc": "STAC item URLs of extra predictor rasters (e.g. an openEO datacube).",
            "id": "#main/extra_predictors",
        }
    )
    main_wf["steps"].append(
        {
            "run": TOOL_ID,
            "in": [{"source": "#main/extra_predictors", "id": "#main/downloadExtraPredictors/urls"}],
            "out": ["#main/downloadExtraPredictors/rasters"],
            "id": "#main/downloadExtraPredictors",
        }
    )
    step = next(s for s in main_wf["steps"] if s["id"] == "#main/SDM>removeCollinearity.yml@97")
    rasters = next(i for i in step["in"] if i["id"].endswith("/rasters"))
    rasters["source"].append("#main/downloadExtraPredictors/rasters")

    PACKED.write_text(json.dumps(doc, indent=4) + "\n")
    print(f"Patched {PACKED}")


if __name__ == "__main__":
    main()
