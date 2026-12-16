# BON in a Box pipelines CWL

CWL export of the [pipeline-repo](https://github.com/GEO-BON/bon-in-a-box-pipelines) scripts and pipelines to CWL tools and workflows.

Those with a log files are exports that did not pass CWL validation.

## Local patches

After regenerating `workflows-packed/`, run `python patches/stac_url_datacube.py`. It turns `data>loadFromStac.yml@150|stac_url` of `SDM_maxEnt_multi_STAC.cwl` into a datacube input (STAC item URLs, e.g. an openEO datacube) whose GeoTIFFs are downloaded instead of running that loadFromStac step.
