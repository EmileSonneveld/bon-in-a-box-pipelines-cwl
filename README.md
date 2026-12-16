# BON in a Box pipelines CWL

CWL export of the [pipeline-repo](https://github.com/GEO-BON/bon-in-a-box-pipelines) scripts and pipelines to CWL tools and workflows.

Those with a log files are exports that did not pass CWL validation.

## Local patches

After regenerating `workflows-packed/`, run `python patches/add_extra_predictors.py` to re-add the optional `extra_predictors` input (STAC item URLs, e.g. an openEO datacube) to `SDM_maxEnt_multi_STAC.cwl`.
