cwlVersion: v1.2
class: CommandLineTool

label: Download STAC item assets
doc: |
  Downloads the GeoTIFF assets of the given STAC items, so they can be used as raster files in a workflow.
  This allows passing rasters by STAC item URL, e.g. an openEO datacube passed to a `string[]` input.

requirements:
  DockerRequirement:
    dockerPull: ghcr.io/geo-bon/bon-in-a-box-pipelines/runner-conda-cwl:sha-5f300f2
  NetworkAccess:
    networkAccess: true
  InitialWorkDirRequirement:
    listing:
      # Avoid dollar-parenthesis and dollar-brace in this script: CWL would evaluate them.
      - entryname: download_stac_item_assets.py
        entry: |
          import json, os, sys, urllib.parse, urllib.request
          for item_url in sys.argv[1:]:
              item = json.load(urllib.request.urlopen(item_url))
              for asset in item.get("assets", {}).values():
                  href = urllib.parse.urljoin(item_url, asset["href"])
                  name = os.path.basename(urllib.parse.urlparse(href).path)
                  if "tiff" in asset.get("type", "") or name.lower().endswith((".tif", ".tiff")):
                      print("Downloading", name, flush=True)
                      urllib.request.urlretrieve(href, name)

baseCommand: [python3, download_stac_item_assets.py]

inputs:
  item_urls:
    type: string[]?
    label: STAC item URLs
    doc: URLs of STAC items. Relative asset hrefs are resolved against the item URL.
    inputBinding:
      position: 1

outputs:
  rasters_out:
    type: File[]
    label: Rasters
    doc: The downloaded GeoTIFF assets.
    outputBinding:
      glob: ["*.tif", "*.tiff"]
