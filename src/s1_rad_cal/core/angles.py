# SPDX-FileCopyrightText: Aresys S.r.l. <info@aresys.it>
# SPDX-License-Identifier: MIT

"""Terrain-corrected incidence and look angles computation."""

import numpy as np
import numpy.typing as npt
from perseo_core.geometry.angles import compute_incidence_angles_core
from perseo_core.geometry.coordinates.conversions import llh2xyz
from perseo_core.geometry.core.angles import compute_nadir_from_sensor_positions
from perseo_core.geometry.geocoding.inverse import inverse_geocoding_monostatic
from perseo_core.geometry.navigation.trajectory import Trajectory
from pyproj import Geod
from scipy.interpolate import LinearNDInterpolator

WGS84 = Geod(ellps="WGS84")


def compute_terrain_normal(
    dem_values: npt.NDArray[np.floating],
    dem_lat_axis: npt.NDArray[np.floating],
    dem_lon_axis: npt.NDArray[np.floating],
) -> npt.NDArray[np.floating]:
    """
    Computes ECEF terrain unit normal vectors via numeric differentiation
    of the llh2xyz transform.

    Parameters
    ----------
    dem_values : npt.NDArray[np.floating]
        DEM heights of shape (N_lat, N_lon).
    dem_lat_axis : npt.NDArray[np.floating]
        Latitude axis in degrees of shape (N_lat,).
    dem_lon_axis : npt.NDArray[np.floating]
        Longitude axis in degrees of shape (N_lon,).

    Returns
    -------
    npt.NDArray[np.floating]
        Array of shape (N_lat, N_lon, 3) with unit normal components (nx, ny, nz).
    """
    if not np.all(np.diff(dem_lon_axis) > 0):
        msg = "dem_lon_axis must be monotonic increasing. If it crosses the antimeridian, unwrap it first"
        raise ValueError(msg)
    if not (np.all(np.diff(dem_lat_axis) > 0) or np.all(np.diff(dem_lat_axis) < 0)):
        msg = "dem_lat_axis must be strictly monotonic"
        raise ValueError(msg)
    if dem_values.shape != (len(dem_lat_axis), len(dem_lon_axis)):
        msg = (
            f"dem_values shape {dem_values.shape} does not match "
            f"axis lengths ({len(dem_lat_axis)}, {len(dem_lon_axis)})"
        )
        raise ValueError(msg)

    lat_rad = np.radians(dem_lat_axis)
    lon_rad = np.radians(dem_lon_axis)

    lat_grid, lon_grid = np.meshgrid(lat_rad, lon_rad, indexing="ij")

    # Stack into (N_lat * N_lon, 3) for llh2xyz, then reshape back to the grid
    llh = np.stack([lat_grid.ravel(), lon_grid.ravel(), dem_values.ravel()], axis=-1)
    xyz = llh2xyz(llh, radians=True).reshape(*dem_values.shape, 3)

    # Numeric partials w.r.t. lat_rad / lon_rad, one vector per grid node
    dR_dlat = np.gradient(xyz, lat_rad, axis=0)
    dR_dlon = np.gradient(xyz, lon_rad, axis=1)

    # Outward normal: East x North = Up
    n_raw = np.cross(dR_dlon, dR_dlat)
    norm = np.linalg.norm(n_raw, axis=-1, keepdims=True)

    return n_raw / norm


def _geocode_dem_to_sar_raster(
    dem_values: npt.NDArray[np.floating],
    dem_lat_axis: npt.NDArray[np.floating],
    dem_lon_axis: npt.NDArray[np.floating],
    trajectory: Trajectory,
    range_times: npt.NDArray[np.floating],
    azimuth_times: npt.NDArray,
    doppler_frequency: float,
    wavelength: float,
    *,
    terrain_normal: bool = False,
) -> tuple[npt.NDArray[np.floating], npt.NDArray[np.floating] | None]:
    """Geocode a DEM into SAR (azimuth time, range time) raster space.

    Each DEM grid point is converted to ECEF and located in the SAR acquisition
    via inverse geocoding, giving each point an (azimuth time, range time)
    coordinate. These scattered (az, rg) points, together with their ECEF
    positions (and, optionally, terrain normals), are then interpolated with a
    single Delaunay triangulation (`LinearNDInterpolator`) onto the regular
    `azimuth_times` / `range_times` raster grid.

    Parameters
    ----------
    dem_values : npt.NDArray[np.floating]
        DEM ellipsoidal heights of shape (N_lat, N_lon).
    dem_lat_axis : npt.NDArray[np.floating]
        Latitude axis in degrees of shape (N_lat,).
    dem_lon_axis : npt.NDArray[np.floating]
        Longitude axis in degrees of shape (N_lon,).
    trajectory : Trajectory
        Sensor trajectory.
    range_times : npt.NDArray[np.floating]
        Range time axis onto which the DEM is interpolated.
    azimuth_times : npt.NDArray
        Azimuth time axis, as PreciseDateTime, onto which the DEM is interpolated.
    doppler_frequency : float
        Doppler frequency centroid used for the inverse geocoding.
    wavelength : float
        Carrier signal wavelength.
    terrain_normal : bool, optional
        If True, also compute ECEF terrain unit normals on the DEM grid and
        interpolate them onto the raster grid alongside the ground points, by
        default False.

    Returns
    -------
    tuple[npt.NDArray[np.floating], npt.NDArray[np.floating] | None]
        `(ground_points_raster, normal_raster)`, where `ground_points_raster`
        has shape `(len(azimuth_times), len(range_times), 3)` with ECEF
        coordinates, and `normal_raster` has the same shape with unit terrain
        normal vectors if `terrain_normal` is True, otherwise None.

    """
    if dem_values.shape != (len(dem_lat_axis), len(dem_lon_axis)):
        msg = "Mismatch between DEM and latitude/longitude axis"
        raise ValueError(msg)

    lat_grid, lon_grid = np.meshgrid(dem_lat_axis, dem_lon_axis, indexing="ij")
    llh = np.column_stack([np.deg2rad(lat_grid.ravel()), np.deg2rad(lon_grid.ravel()), dem_values.ravel()])
    ecef = llh2xyz(llh)

    az_time, rg_time = inverse_geocoding_monostatic(
        trajectory=trajectory,
        ground_points=ecef,
        doppler_frequencies=doppler_frequency,
        wavelength=wavelength,
        az_initial_time_guesses=np.full(len(ecef), azimuth_times[len(azimuth_times) // 2]),
    )
    az0 = np.min(az_time)
    src_points = np.column_stack([az_time - az0, rg_time])
    az_grid, rg_grid = np.meshgrid(azimuth_times - az0, range_times, indexing="ij")

    normal_raster = None
    if terrain_normal:
        normals = compute_terrain_normal(dem_values, dem_lat_axis, dem_lon_axis).reshape(-1, 3)
        interp = LinearNDInterpolator(src_points, np.hstack([ecef, normals]), fill_value=np.nan, rescale=True)
    else:
        interp = LinearNDInterpolator(src_points, ecef, fill_value=np.nan, rescale=True)
    raster = interp(az_grid, rg_grid)
    ground_points_raster = raster[..., :3]
    if terrain_normal:
        normal_raster = raster[..., 3:]
        norm = np.linalg.norm(normal_raster, axis=-1, keepdims=True)
        norm = np.where(norm > np.finfo(float).eps, norm, np.nan)
        normal_raster = normal_raster / norm

    return ground_points_raster, normal_raster


def compute_terrain_corrected_incidence_angles(
    dem_values: npt.NDArray[np.floating],
    dem_lat_axis: npt.NDArray[np.floating],
    dem_lon_axis: npt.NDArray[np.floating],
    trajectory: Trajectory,
    range_times: npt.NDArray[np.floating],
    azimuth_times: npt.NDArray,
    *,
    radians: bool = True,
    doppler_frequency: float = 0.0,
    wavelength: float = 1.0,
) -> npt.NDArray[np.floating]:
    """Compute incidence angles taking into account terrain elevation and slope.

    Parameters
    ----------
    dem_values : npt.NDArray[np.floating]
        DEM ellipsoidal heights of shape (N_lat, N_lon). Area covered by DEM
        must correspond to scene area defined by range and azimuth times
    dem_lat_axis : npt.NDArray[np.floating]
        Latitude axis in degrees of shape (N_lat,).
    dem_lon_axis : npt.NDArray[np.floating]
        Longitude axis in degrees of shape (N_lon,).
    trajectory : Trajectory
        Sensor trajectory.
    range_times : npt.NDArray[np.floating]
        Range time axis.
    azimuth_times : npt.NDArray
        Azimuth time axis, as PreciseDateTime
    radians : bool, optional
        output angles are expressed in radians if this flag is set to True (default), if False are expressed in degrees
    doppler_frequency : float, optional
        doppler frequency centroid value to perform the inverse geocoding, by default 0.0
    wavelength : float, optional
        carrier signal wavelength, by default 1.0

    Returns
    -------
    npt.NDArray[np.floating]
        incidence angles with shape (len(azimuth_times), len(range_times))

    """
    ground_points, normals = _geocode_dem_to_sar_raster(
        dem_values,
        dem_lat_axis,
        dem_lon_axis,
        trajectory,
        range_times,
        azimuth_times,
        doppler_frequency,
        wavelength,
        terrain_normal=True,
    )

    n_az, n_rng = len(azimuth_times), len(range_times)
    sensor_positions = np.broadcast_to(trajectory.position(azimuth_times)[:, np.newaxis, :], ground_points.shape)

    angles = compute_incidence_angles_core(
        sensor_positions=sensor_positions.reshape(-1, 3),
        ground_points=ground_points.reshape(-1, 3),
        surface_normals=normals.reshape(-1, 3),
        assume_surface_normals_normalized=True,
    ).reshape(n_az, n_rng)

    if not radians:
        return np.rad2deg(angles)
    return angles


def compute_terrain_corrected_look_angles(
    dem_values: npt.NDArray[np.floating],
    dem_lat_axis: npt.NDArray[np.floating],
    dem_lon_axis: npt.NDArray[np.floating],
    trajectory: Trajectory,
    range_times: npt.NDArray[np.floating],
    azimuth_times: npt.NDArray,
    *,
    radians: bool = True,
    doppler_frequency: float = 0.0,
    wavelength: float = 1.0,
) -> npt.NDArray[np.floating]:
    """Compute look angles for each pixel of the raster defined azimuth and range time axis, taking DEM into account.

    Parameters
    ----------
    dem_values : npt.NDArray[np.floating]
        DEM ellipsoidal heights of shape (N_lat, N_lon). Area covered by DEM
        must correspond to scene area defined by range and azimuth times
    dem_lat_axis : npt.NDArray[np.floating]
        Latitude axis in degrees of shape (N_lat,).
    dem_lon_axis : npt.NDArray[np.floating]
        Longitude axis in degrees of shape (N_lon,).
    trajectory : Trajectory
        Sensor trajectory.
    range_times : npt.NDArray[np.floating]
        Range time axis.
    azimuth_times : npt.NDArray
        Azimuth time axis, as PreciseDateTime
    radians : bool, optional
        output angles are expressed in radians if this flag is set to True (default), if False are expressed in degrees
    doppler_frequency : float, optional
        doppler frequency centroid value to perform the inverse geocoding, by default 0.0
    wavelength : float, optional
        carrier signal wavelength, by default 1.

    Returns
    -------
    npt.NDArray[np.floating]
        look angles with shape (len(azimuth_times), len(range_times))

    """
    ground_points, _ = _geocode_dem_to_sar_raster(
        dem_values=dem_values,
        dem_lat_axis=dem_lat_axis,
        dem_lon_axis=dem_lon_axis,
        trajectory=trajectory,
        range_times=range_times,
        azimuth_times=azimuth_times,
        doppler_frequency=doppler_frequency,
        wavelength=wavelength,
        terrain_normal=False,
    )
    sensor_positions = trajectory.position(azimuth_times)
    angles = _look_angles_from_ecef_positions(
        sensor_pos_ecef=sensor_positions,
        ground_pos_ecef=ground_points,
    )
    if not radians:
        return np.rad2deg(angles)
    return angles


def _look_angles_from_ecef_positions(
    sensor_pos_ecef: npt.NDArray[np.floating], ground_pos_ecef: npt.NDArray[np.floating]
) -> npt.NDArray[np.floating]:
    """Compute look angles from sensor and ground ECEF positions.

    Parameters
    ----------
    sensor_pos_ecef : npt.NDArray[np.floating]
        Sensor positions with shape (L, 3), where L is the number of unique sensor
        positions (e.g. one per azimuth line).
    ground_pos_ecef : npt.NDArray[np.floating]
        Ground positions with shape (L, M, 3), where M is the number of ground points
        per sensor position (e.g. one per range sample).

    Returns
    -------
    npt.NDArray[np.floating]
        Look angles with shape (L, M) in radians, where L is the number of sensor positions and M is the
        number of ground points per sensor position.

    """
    if sensor_pos_ecef.ndim != 2 or sensor_pos_ecef.shape[1] != 3:
        msg = f"sensor_pos_ecef must have shape (L, 3), got {sensor_pos_ecef.shape}"
        raise ValueError(msg)
    if ground_pos_ecef.ndim != 3 or ground_pos_ecef.shape[2] != 3:
        msg = f"ground_pos_ecef must have shape (L, M, 3), got {ground_pos_ecef.shape}"
        raise ValueError(msg)
    if sensor_pos_ecef.shape[0] != ground_pos_ecef.shape[0]:
        msg = (
            f"Azimuth dimension mismatch (L). Sensor has L={sensor_pos_ecef.shape[0]}, "
            f"but Ground has L={ground_pos_ecef.shape[0]}."
        )
        raise ValueError(msg)

    nadir = compute_nadir_from_sensor_positions(sensor_positions=sensor_pos_ecef)
    nadir_hat = nadir / np.linalg.norm(nadir, axis=-1, keepdims=True)

    los = ground_pos_ecef - sensor_pos_ecef[:, np.newaxis, :]
    los_hat = los / np.linalg.norm(los, axis=-1, keepdims=True)

    return np.arccos(np.clip(np.einsum("lmk,lk->lm", los_hat, nadir_hat), -1.0, 1.0))
