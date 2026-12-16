# BON in a Box pipelines CWL

CWL export of the [pipeline-repo](https://github.com/GEO-BON/bon-in-a-box-pipelines) scripts and pipelines to CWL tools and workflows.

Those with a log files are exports that did not pass CWL validation.

## Local patches

The export deletes `tools/`, `workflows/` and `workflows-packed/`. Additions on top of the export live in `patches/` and are re-applied (idempotently, including packing and validation) with:

```bash
python patches/apply_patches.py
```

Currently this adds `tools/data/downloadStacItemAssets.cwl` and an optional `extra_predictors` input (STAC item URLs, e.g. an openEO datacube) to `SDM/SDM_maxEnt_multi_STAC`.
