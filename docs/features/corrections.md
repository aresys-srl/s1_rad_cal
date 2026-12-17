---
icon: lucide/list-checks
title: MPC Radiometric Corrections
tags:
    - radiometric corrections
    - radiometric re-calibration
---

# MPC Radiometric Corrections

This page describes the radiometric corrections applied by the software, based on the
recalibration parameters published by the SAR Mission Performance Centre (SAR-MPC).

## Prerequisites: auxiliary data files

Auxiliary Data Files (ADF) such as `AUX_CAL` and `AUX_PP1` are required inputs for the
corrections. To find the most recent files and download them, you can use the open-source tool
[mpc.sentinel1_adf_management](https://github.com/s1tools/mpc.sentinel1_adf_management);
see its documentation for installation and usage.

Alternatively, you can download files manually and browse ADF lists on the
[official SAR-MPC website](https://sar-mpc.eu/).

## Absolute calibration constant

The absolute calibration constant is a scaling factor used by the Sentinel-1 Level-1 processor
to convert raw pixel intensity values (Digital Numbers, DN) into normalized radar backscatter.

The constants distributed with Sentinel-1 products are derived from calibration activities
performed by SAR-MPC. Updated constants are published in the `AUX_CAL` files available from the
[SAR-MPC AUX_CAL repository](https://sar-mpc.eu/adf/aux_cal/).

The correction is a constant scaling factor applied to linear data:

$$
\text{absolute calibration correction} = \frac{\text{original absolute calibration constant}}{\text{updated absolute calibration constant}}
$$

## Processing gain

The processing gain is a mode and polarization dependent scaling factor applied during Level-1
processing. It is required for accurate absolute radiometric calibration and reprocessing.

The gain values used to generate a Level-1 product are not stored in the product annotations.
They are recorded in the history information of the `AUX_PP1` files. The software therefore:

1. identifies the processing gain applied during the original Level-1 processing;
2. retrieves the updated processing gain from a user-provided `AUX_PP1` dataset;
3. applies the correction.

As with the absolute calibration constant, the correction is a constant scaling factor applied
to linear data:

$$
\text{processing gain correction} = \frac{\text{updated processing gain}}{\text{original processing gain}}
$$

### Setting up the `AUX_PP1` dataset

Automatic matching requires a local collection of `AUX_PP1` files. A default dataset is
included in `data/AUX_PP1`. You can also build your own by downloading files from the
[SAR-MPC AUX_PP1 repository](https://sar-mpc.eu/adf/aux_pp1/).

Provide the dataset location through the `AUX_PP1_DATASET` environment variable:

=== "Linux"

    ```bash
    export AUX_PP1_DATASET=/path/to/AUX_PP1/dataset
    ```

=== "Windows (PowerShell)"

    ```powershell
    $env:AUX_PP1_DATASET = "C:\path\to\AUX_PP1\dataset"
    ```

!!! warning

    All `AUX_PP1` files must be extracted before running the software. Compressed archives
    are not supported.

## Elevation antenna pattern

The elevation antenna pattern (EAP) correction compensates for range-dependent variations in
antenna gain, using the complex two-way antenna gain patterns in the `AUX_CAL` files to restore
accurate absolute radiometric measurements.

### Terrain-induced variations (optional)

In the configuration file you can choose whether to account for terrain-induced variations in
elevation angle using the
[GETASSE30 Digital Elevation Model (DEM)](https://step.esa.int/main/wp-content/help/versions/9.0.0/snap/org.esa.snap.snap.help/desktop/GETASSE30ElevationModel.html).
When enabled, the DEM is used to compute the local elevation angles needed to interpolate the
EAP correctly.

The DEM location is set in the configuration file; see
[configuration](CLI.md#configuration-file). Tiles can be downloaded from the
[ESA official archive](https://step.esa.int/auxdata/dem/GETASSE30/) and must be placed,
extracted, directly in the configured folder. The software expects the raw binary tile files
(e.g. `45N015E.GETASSE30`).

!!! warning

    GETASSE30 tiles are distributed as ZIP files and must be extracted before use.

### Algorithm

1. Retrieve the original EAP from the product metadata.
2. Compute the look angles, then subtract the roll to obtain the elevation angle.
3. Retrieve the updated EAP from the `AUX_CAL` file.
4. For each raster pixel, interpolate the updated EAP at the computed elevation angle.
5. Multiply each pixel by the correction:

$$
\text{EAP correction} = \sqrt{\left|\frac{\text{original EAP}}{\text{updated EAP}}\right|} e^{\mathrm{i} \phase{\frac{\text{original EAP}}{\text{updated EAP}}}}
$$

For GRD products only the magnitude of the correction is applied, since GRD data carry no phase.

## Examples

<figure>
  <img src="../assets/correction_example.png" alt="Sentinel-1C IW1 backscatter over northern Italy before and after radiometric correction">
  <figcaption>
    Effect of the radiometric corrections on Sentinel-1C IW1 data over northern Italy,
    including terrain-induced variations.
  </figcaption>
</figure>