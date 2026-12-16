---
icon: lucide/sparkles
title: "Overview"
tags:
    - radiometry
    - radiometric re-calibration
---

# Radiometric Re-Calibration Tool

`s1-rad-cal` is the Aresys' radiometric re-calibration tool for Sentinel-1 L1 SLC and GRD products.

This software was developed in the framework of the SAR Mission Performance Cluster (MPC) Service.
The SAR MPC Service is financed by the European Union, through the Copernicus Programme implemented by ESA.
Views and opinion expressed are however those of the author(s) only and the European Commission and/or ESA cannot be held responsible for any use which may be made of the information contained therein.

<div style="display: flex; justify-content: space-around; align-items: center; gap: 20px;">
    <img src="assets/logo sar-mpc_transparent.png" width="30%">
    <img src="assets/ESA_Logo_DS.png" width="30%">
    <img src="assets/LOGO_CE_EN_RGB_VERTICAL_POS.png" width="30%">
</div>

## MPC Corrections

On the basis of the information provided by the [Sentinel-1 MPC](https://sar-mpc.eu/), this tool applies a set of radiometric corrections to Sentinel-1 Level-1 products in order to improve the consistency and accuracy of radar backscatter measurements. The supported MPC corrections are:

- Absolute calibration constant correction
- Processing gain correction
- Elevation antenna pattern (EAP) correction

Each of these corrections requires auxiliary information provided by Sentinel-1 calibration products. Refer to the [radiometric corrections](features\corrections.md) for further information.

## Thermal De-Noising

This tool can remove thermal noise annotated in products metadata through the noise vectors. Refer to [thermal de-noising](features\denoising.md) for further information.

## Atmospheric Attenuation

This tool can compensate for attenuation by atmospheric gases by applying the [Recommendation ITU-R 676](https://www.itu.int/rec/R-REC-p.676/en). Refer to [atmospheric attenuation](features/atmospheric_attenutation.md) for further information.

## Local Incidence Angle

This tool, if provided with a digital elevation model (DEM), can perform a terrain-based radiometric quantity conversion: it can indeed compute the local incidence angle $\theta_{LIN}$ -i.e. the angle 
between the radar beam and the line perpendicular to the local terrain surface- by projecting the DEM data into SAR space. While accounting for local terrain surface, effects such as *shadowing*, *layover*, and *foreshortening* are neglected, so this radiometric conversion does not aim to substitute proper terrain
flattening as mentioned in  *Flattening Gamma: Radiometric Terrain Correction for SAR Imagery* ([Small, 2011](#small2011)).

<figure>
  <img src="assets/angles_with_dem.png" alt="Comparison between angles computed with and without a DEM">
  <figcaption>Incidence and look angles computed with and without the GETASSE30 DEM, for an area over Northern Italy</figcaption>
</figure>


## References

<a id="small2011"></a>

Small, D. (2011). *Flattening Gamma: Radiometric Terrain Correction for SAR Imagery*. 
IEEE Transactions on Geoscience and Remote Sensing, 49, 3081–3093.  
[https://doi.org/10.1109/TGRS.2011.2120616](https://doi.org/10.1109/TGRS.2011.2120616)
