---
icon: lucide/audio-lines
tags:
    - de-noising
    - thermal noise
    - noise vectors
---

# Thermal De-Noising

Sentinel-1 products report thermal noise vectors in their metadata. To remove thermal noise, this tool interpolates the noise vectors to the pixel grid and subtracts the resulting noise power from the original pixel intensity.

## Clipping

After subtraction, some pixels may end up with negative power, especially in low-backscatter areas. How these pixels are handled is controlled by the **clipping** option in the configuration:

- **Clipping disabled (default):** negative values are kept. This preserves ensemble statistics, since the noise estimate is removed without biasing the distribution.
- **Clipping enabled:** any pixel whose de-noised intensity falls below zero is set to zero. This avoids non-physical negative power and preserves the phase of the signal.

## SLC products

Let $z$ be the calibrated SLC complex pixel value and $\eta$ the noise power. With clipping disabled, the de-noised value $z_{den}$ is:

$$
z_{den} = \begin{cases}
      \operatorname{sign}\left(|z|^2 - \eta\right) \cdot z \sqrt{\dfrac{\left||z|^2 - \eta\right|}{|z|^2}} & \text{if } z \neq 0 \\
      0 & \text{otherwise}
\end{cases}
$$

With clipping enabled:

$$
z_{den} = \begin{cases}
      z \sqrt{\dfrac{\max\left(|z|^2 - \eta,\ 0\right)}{|z|^2}} & \text{if } z \neq 0 \\
      0 & \text{otherwise}
\end{cases}
$$

When clipping is disabled and $|z|^2 < \eta$, the sign term flips the sign of $z$, which shifts its phase by $\pi$. With clipping enabled, the pixel is set to zero instead, so the phase of all remaining pixels is unchanged.

## GRD products

GRD products are de-noised in the same way. Let $x$ be the calibrated GRD real pixel value and $\eta$ the noise power. With clipping disabled:

$$
x_{den} = \operatorname{sign}\left(x^2 - \eta\right) \cdot \sqrt{\left|x^2 - \eta\right|}
$$

With clipping enabled:

$$
x_{den} = \sqrt{\max\left(x^2 - \eta,\ 0\right)}
$$

!!! tip

    Leaving clipping disabled may improve the statistical properties of multilooking or pooling operations, but it can introduce non-physical values and may break the assumptions of subsequent processing steps. If later steps use the phase of the signal (e.g. interferometry), **enable clipping**.

## External noise vectors

Instead of the noise vectors embedded in the product metadata, you can supply your own noise vector files. To do so, provide a folder containing **all** the expected calibration noise XML files:

- The folder must contain one XML file for each channel.
- Each file must have the same name as the corresponding original calibration noise XML file.

See [configuration](CLI.md#configuration-file) for more information.