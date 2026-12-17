---
icon: lucide/cloudy
tags:
    - attenuation
    - atmosphere
    - ITU-R
    - weather
---

# Atmospheric Attenuation

As a radar signal travels through the atmosphere, part of its energy is absorbed by gas molecules, mainly oxygen and water vapour. This reduces the received power and, if left uncorrected, biases the radiometric calibration. `s1-rad-cal` estimates this loss using [ITU-R Recommendation P.676](https://www.itu.int/rec/R-REC-p.676/en), published by the Radiocommunication Sector of the International Telecommunication Union (ITU-R).

!!! tip "Is this correction relevant for Sentinel-1?"
    Sentinel-1 operates in the C-band, at a centre frequency of approximately 5.405 GHz.
    At this frequency, gaseous absorption is very small and often negligible, so this correction is **optional** and mainly useful for quantifying residual error or for high-accuracy work.

## Background

Oxygen and water vapour have resonant molecular transitions. When the wave frequency is close to one of these resonances, the molecules absorb more energy. At 5.405 GHz the radar operates well away from the strongest lines, which is why the effect is small.

Recommendation P.676 provides models to estimate this attenuation as a function of:

- frequency
- pressure
- temperature
- water vapour density
- elevation angle
- total column vertically-integrated water vapour
- terrain height

The total specific attenuation is the sum of the oxygen and water-vapour contributions:

$$
\gamma = \gamma_o + \gamma_w
$$

where $\gamma$ is the total gaseous specific attenuation (dB/km), and $\gamma_o$ and $\gamma_w$ are the oxygen and water-vapour contributions, respectively.

The total attenuation $A$ (dB) along a propagation path of length $L$ is obtained by integrating the specific attenuation along the path:

$$
A = \int_0^L \gamma(s) \, ds
$$

For SAR acquisitions the signal travels from the sensor to the ground and back, so for Sentinel-1 the path length $L$ is twice the slant-range distance.

## Implementation

`s1-rad-cal` computes the attenuation with the [ITU-Rpy package](https://itu-rpy.readthedocs.io/en/latest/index.html), a Python implementation of Recommendation P.676. The terrain height used in the calculation can be set in one of two ways:

| Option | Description |
|--------|-------------|
| GETASSE30 DEM | Uses the real terrain height at each location (more accurate over relief). |
| Zero height | Assumes the surface is at sea level (faster, no DEM required). |


The resulting attenuation is projected onto SAR geometry and interpolated along the range and azimuth time axes.

## Weather Dataset

The model needs the following meteorological inputs:

| Variable | Unit |
|----------|------|
| Temperature | °C |
| Pressure | hPa |
| Water vapour density | g/m³ |
| Total column vertically-integrated water vapour | kg/m² |


`s1-rad-cal` provides two [CLI utilities](CLI.md#cli-utilities) to download these variables from the [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/) (CDS) in the format the tool expects.

!!! note "CDS account required"
    Before using these utilities you must [set up your CDS API key](https://cds.climate.copernicus.eu/how-to-api).

## Example

<figure>
  <img src="../assets/atmospheric_attenuation.png" alt="Four maps showing pressure, water vapour density, temperature, and the resulting atmospheric attenuation over Southern Italy">
  <figcaption>
    Pressure, water vapour density, temperature, and the resulting atmospheric attenuation over an area in Southern Italy.
    The attenuation is then projected onto SAR geometry and interpolated along the range and azimuth time axes.
  </figcaption>
</figure>