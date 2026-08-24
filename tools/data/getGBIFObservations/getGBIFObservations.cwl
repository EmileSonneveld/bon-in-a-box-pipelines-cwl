#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: CommandLineTool

# To run this step individually:
# cwltool <path/url to cwl file> --envFolder="./env" [optional inputs] --environment="path/or/url/to/runner.env"
# envFolder will keep conda environments between runs.
# environment is a URL (http/https), file:// URI, or local path; necessary when the script requires credentials.

label: GBIF Observations from Download API
doc:
  - |
    Description:
    Load complete GBIF data from GBIF download API
  - "Lifecycle tag: Core."
  - |
    Authors:
    Guillaume Larocque (https://orcid.org/0000-0002-5967-9156)


requirements:
  InlineJavascriptRequirement:
    expressionLib:
      - |
        function extractOutput(outputFiles, key) {
          if (!outputFiles || outputFiles.length === 0) return null;
          var value = JSON.parse(outputFiles[0].contents)[key]
          if (value === undefined) return null

          if(inputs.runFolder != null) {
            if(Array.isArray(value)) {
              value = value.map(function (item) {
                if(typeof item.replace === "function")
                  return item.replace(inputs.runFolder.path, runtime.outdir);
                else return item
              });
            } else if(typeof value.replace === "function") {
              value = value.replace(inputs.runFolder.path, runtime.outdir);
            }
          }
          return value;
        }
  InplaceUpdateRequirement:
    inplaceUpdate: true
  NetworkAccess:
    networkAccess: true
  InitialWorkDirRequirement:
    listing: |
      ${
        return [
        ].concat(
          inputs.envFolder
            ? {
                entry: inputs.envFolder,
                entryname: "/conda-envs",
                writable: inputs.envFolderWritable
              }
            : { // fallback
                entry: { "class": "Directory", "basename": "conda-envs", "listing": [] },
                entryname: "/conda-envs",
                writable: true
              }
        ).concat(
          inputs.runFolder
            ? [{ entry: inputs.runFolder, writable: true }]
            : []
        ).concat( // For debugging, overrides /scripts
          inputs.scripts_root
            ? [{ entry: inputs.scripts_root, entryname: "/scripts" }]
            : []
        );
      }


  DockerRequirement:
    dockerPull: ghcr.io/geo-bon/bon-in-a-box-pipelines/runner-conda-cwl:cwl-poc
    # dockerImageId: conda-cwl-runner-local
    # dockerFile:
    #     $include: ../runners/cwl/conda-cwl.dockerfile

  EnvVarRequirement:
    envDef:
      CONDA_PKGS_DIRS: /conda-env-yml/pkgs
      CONDA_ENVS_PATH: /opt/conda/envs:/conda-env-yml/envs
      SCRIPT_LOCATION: /scripts
      SCRIPT_STUBS_LOCATION: /script-stubs
      USERDATA_LOCATION: /userdata
      OUTPUT_LOCATION: "$(inputs.runFolder ? inputs.runFolder.path : runtime.outdir)"

baseCommand: ["bash", "-c"]
arguments:
  - |
    log=$OUTPUT_LOCATION/logs.txt
    rm -f $log
    mkdir -p /conda-env-yml/pkgs /conda-env-yml/envs

    : > /tmp/runner.env
    ${
      return "ENV_LOCATION=" + JSON.stringify(inputs.environment || "");
    }
    if [ -n "$ENV_LOCATION" ]; then
      case "$ENV_LOCATION" in
        http://*|https://*)
          curl -fsSL "$ENV_LOCATION" -o /tmp/runner.env
          ;;
        file://*)
          cp "\${ENV_LOCATION#file://}" /tmp/runner.env
          ;;
        *)
          cp "$ENV_LOCATION" /tmp/runner.env
          ;;
      esac
      set -a
      source /tmp/runner.env
      set +a
    fi

    cat > "$OUTPUT_LOCATION/input.json" <<'JSON'
    ${
      return JSON.stringify({
        taxa: inputs.taxa,
        bbox_crs: inputs.bbox_crs,
        min_year: inputs.min_year,
        max_year: inputs.max_year,
      }, null, 2);
    }
    JSON
    echo "Running in $OUTPUT_LOCATION" | tee -a $log
    echo "Inputs:" | tee -a $log
    cat $OUTPUT_LOCATION/input.json | tee -a $log

    source $SCRIPT_STUBS_LOCATION/system/condaEnvironment.sh $OUTPUT_LOCATION "data__getGBIFObservations__getGBIFObservations" \
    "channels: [conda-forge]
    dependencies: [pygbif, pandas, pyproj]
    name: data__getGBIFObservations__getGBIFObservations
    " /conda-envs $(inputs.condaPackURL) >> "$log" 2>&1

    python3 \
      $SCRIPT_STUBS_LOCATION/system/scriptWrapper.py \
      $OUTPUT_LOCATION \
      $SCRIPT_LOCATION/$(inputs.scriptPath) \
      2>&1 | tee -a $log
    scriptExitCode=\${PIPESTATUS[0]}
    echo "Script exited with code $scriptExitCode" | tee -a $log

    # openEO's EOAP-CWL runtime expects a STAC catalog among the CWL outputs, but this
    # tool only produces a plain observations file. Generate a minimal STAC catalog
    # here so the openEO backend can locate a STAC root among the results.
    python3 -c "
    import json, os
    output_location = os.environ['OUTPUT_LOCATION']
    output_json_path = os.path.join(output_location, 'output.json')
    output = {}
    if os.path.exists(output_json_path):
        output = json.load(open(output_json_path))
    catalog = {'type': 'Catalog', 'stac_version': '1.0.0', 'id': 'gbif-observations', 'description': 'GBIF observations catalog', 'links': [], 'gbif_doi': output.get('gbif_doi'), 'total_records': output.get('total_records')}
    json.dump(catalog, open(os.path.join(output_location, 'catalog.json'), 'w'))
    "

    if [[ "$OUTPUT_LOCATION" != "$(runtime.outdir)" ]]; then
      echo "Copying results from run folder to CWL output directory" | tee -a $log
      cp -a "$OUTPUT_LOCATION"/. "$(runtime.outdir)"/
    fi

    source $SCRIPT_STUBS_LOCATION/system/condaPackEnvironment.sh data__getGBIFObservations__getGBIFObservations /conda-envs >> "$log" 2>&1

    exit "$scriptExitCode"

inputs:
  #################
  # Script inputs #
  #################
  taxa:
    type: string[]?
    label: Taxa list
    doc: Comma-separated list of [taxa](https://en.wikipedia.org/wiki/Taxon). Each value could be a species name, order, class, genus, kingdom or family, as long as it is an exact match with the GBIF taxonomic backbone. Individual species can be looked up [on the GBIF website](https://www.gbif.org/species/).
    default:
    - Acer saccharum
    - Acer nigrum

  bbox_crs:
    label: Bounding box and CRS
    doc: Select a bounding box and CRS. This defines the geographic extent of the analysis as a bounding box, along with its coordinate reference system (CRS). A larger extent increases computation time.
    type:
      type: record
      name: crsBBox
      fields:
      - name: CRS
        type:
          name: CRSDefinition
          type: record
          fields:
          - name: unit
            type: string?
          - name: code
            type: int?
          - name: authority
            type: string?
          - name: name
            type: string?
          - name: CRSBboxWGS84
            type: float[]?
          - name: proj4Def
            type: string?
          - name: wktDef
            type: string?
      - name: bbox
        type: float[]

  min_year:
    type: string?
    label: Minimum year or start date
    doc: Earliest year for GBIF records. Accepts YYYY or YYYY-MM-DD; if a full date is supplied, only the year is used.
    default: '2010'

  max_year:
    type: string?
    label: Maximum year or end date
    doc: Latest year for GBIF records. Accepts YYYY or YYYY-MM-DD; if a full date is supplied, only the year is used.
    default: '2024'



  ###################
  # Run environment #
  ###################

  envFolder:
    type: Directory?
    doc: Folder for conda-pack to export environments. This avoids downloading/resolving the same environment multiple times.

  envFolderWritable:
    type: boolean
    doc:
      Whether the envFolder should be writable. If false, the folder will be mounted read-only.
      In that case, the conda environment needs to be present as an unpacked conda-pack beforehand otherwise the script can't run.
      envFolderWritable must be false when running in a workflow, but can be true when ran as an individual tool.
    default: true

  runFolder:
    type: Directory?
    doc:
      Optional. This folder will keep the input.json, output.json, logs.txt, and any other file saved by the script.
      If left blank, a temporary folder will be used and discarded after the run.

  environment:
    type: string?
    doc:
      Optional. URL (http/https), file:// URI, or local path pointing to a BON in a Box runner.env
      file, necessary for scripts requiring credentials. Provided as a string (rather than a CWL
      File) so this tool downloads/copies it itself with curl, avoiding the need for the CWL runner
      to stage/bind-mount a remotely-fetched file. If not provided, an empty one will be used.

  #################################################################
  # The following inputs should not be changed in a regular setup #
  #################################################################

  condaPackURL:
    type: string
    doc: Base URL to check for conda-pack environments.
    default: https://object-arbutus.alliancecan.ca/swift/v1/3857940e33774dca8ae21e4999fe402e/conda-pack/

  scriptPath:
    type: string
    doc: Path to the script, relative to scripts root.
    default: data/getGBIFObservations/getGBIFObservations.py

  scripts_root:
    type: Directory?
    doc: Root folder for scripts. Use this to override the image's scripts while debugging.

outputs:
  observations_file:
    type: File
    label: Observations
    doc: Tab-separated file containing all GBIF occurrence records retrieved for the specified taxa, bounding box, and time range. Each row represents one observation. Used as input to subsequent modeling steps.
    outputBinding:
      glob: "output.json"
      loadContents: true
      outputEval: |
        ${
          var value = extractOutput(self, "observations_file");
          if (value === null) return null;
          return { class: "File", location: "file://" + value };
        }

  total_records:
    type: int
    label: Total number of occurrences
    doc: Count of occurrence records returned by the GBIF query. Use this to gauge data availability before running the model — very low counts (e.g. <20) may produce unreliable results.
    outputBinding:
      glob: "output.json"
      loadContents: true
      outputEval: |
        ${
          var value = extractOutput(self, "total_records");
          if (value === null) return null;
          return parseInt(value);
        }

  gbif_doi:
    type: string
    label: DOI of GBIF download
    doc: A permanent DOI assigned to this specific GBIF data download. Must be cited in any publication using these data — see [GBIF's citation guidelines](https://www.gbif.org/citation-guidelines).
    outputBinding:
      glob: "output.json"
      loadContents: true
      outputEval: |
        ${
          var value = extractOutput(self, "gbif_doi");
          return value;
        }


  logs:
    type: File
    outputBinding:
      glob: "logs.txt"

  stac_catalog:
    type: File
    label: STAC catalog
    doc: Minimal STAC catalog generated to satisfy openEO's EOAP-CWL runtime, which expects a STAC root among the CWL outputs.
    outputBinding:
      glob: "catalog.json"
