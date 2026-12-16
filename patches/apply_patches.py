#!/usr/bin/env python3
"""
Re-apply local additions on top of a fresh CWL export (CWLExportMain deletes tools/, workflows/ and workflows-packed/).
Idempotent: running it twice gives the same result. Fails loudly when the generated files no longer match.

Usage: python patches/apply_patches.py   (requires cwltool for packing and validation)
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATCHES = Path(__file__).resolve().parent
WORKFLOW = "SDM/SDM_maxEnt_multi_STAC"

EXTRA_PREDICTORS_INPUT = """\
  extra_predictors:
    type: string[]?
    label: Extra predictors
    doc: Optional STAC item URLs of additional predictor rasters (GeoTIFF assets), e.g. an openEO datacube. They are aligned to the first STAC raster and go through collinearity removal like the other predictors.

"""

DOWNLOAD_STEP = """\
  downloadExtraPredictors:
    run: ../../tools/data/downloadStacItemAssets.cwl
    in:
      item_urls: extra_predictors
    out: [rasters_out]


"""

TEMPLATE_LINE = "extra_predictors:  # array of type 'string' (optional). STAC item URLs of extra predictor rasters.\n"


def insert_before(text: str, anchor: str, block: str) -> str:
    if anchor not in text:
        sys.exit(f"Anchor not found: {anchor!r}")
    return text.replace(anchor, block + anchor, 1)


def patch_workflow(path: Path):
    text = path.read_text()
    if "\n  extra_predictors:\n" in text:
        print(f"Already patched: {path.relative_to(ROOT)}")
        return
    text = insert_before(text, "  ###################\n  # Run environment #\n", EXTRA_PREDICTORS_INPUT)
    text = insert_before(text, "\noutputs:\n", DOWNLOAD_STEP)
    text, n = re.subn(
        r"(\n  SDM>removeCollinearity\.yml@\d+:\n(?:    .*\n|\n)*?      rasters:\n        source: \[[^\]]*)\]",
        r"\1, downloadExtraPredictors/rasters_out]",
        text,
        count=1,
    )
    if n != 1:
        sys.exit("Could not find the rasters source of removeCollinearity")
    path.write_text(text)
    print(f"Patched: {path.relative_to(ROOT)}")


def patch_template(path: Path):
    text = path.read_text()
    if TEMPLATE_LINE not in text:
        path.write_text(text.rstrip("\n") + "\n" + TEMPLATE_LINE)


def cwltool(*args: str) -> str:
    return subprocess.run(["cwltool", *args], check=True, capture_output=True, text=True, cwd=ROOT).stdout


def main():
    for src in (PATCHES / "tools").rglob("*.cwl"):
        dst = ROOT / "tools" / src.relative_to(PATCHES / "tools")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        cwltool("--validate", str(dst))

    workflow = ROOT / "workflows" / f"{WORKFLOW}.cwl"
    patch_workflow(workflow)
    cwltool("--validate", str(workflow))

    packed = ROOT / "workflows-packed" / f"{WORKFLOW}.cwl"
    packed.write_text(cwltool("--pack", str(workflow)))
    cwltool("--validate", str(packed))

    for folder in ("workflows", "workflows-packed"):
        patch_template(ROOT / folder / f"{WORKFLOW}_template.yml")
    print("Done.")


if __name__ == "__main__":
    main()
