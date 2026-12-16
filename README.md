# BON in a Box pipelines CWL

CWL export of the [pipeline-repo](https://github.com/GEO-BON/bon-in-a-box-pipelines) scripts and pipelines to CWL tools and workflows.

Those with a log files are exports that did not pass CWL validation.

## Local patches

After regenerating `workflows-packed/`, run `python patches/stac_url_datacube.py`. With it, `data>loadFromStac.yml@150|stac_url` of `SDM_maxEnt_multi_STAC.cwl` also accepts a static STAC catalog (e.g. an openEO datacube) when `data>loadFromStac.yml@150|collections_items` is `[]`. Its GeoTIFFs are then used instead of running that loadFromStac step. The workflow inputs stay the same.
