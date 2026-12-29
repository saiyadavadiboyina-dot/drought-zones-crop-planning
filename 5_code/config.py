"""Settings shared by every step."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "4_data"
BOUNDARY = DATA / "boundary"

START, END = "2000-01", "2025-12"
AREA = [37.5, 68.0, 6.5, 97.5]  # north, west, south, east

DATASET = {
    "hourly": "reanalysis-era5-land",
    "monthly": "reanalysis-era5-land-monthly-means",
}
STATE_VARS = ["2m_temperature", "volumetric_soil_water_layer_1", "volumetric_soil_water_layer_2"]
FLUX_VARS = ["total_precipitation", "potential_evaporation"]

# Monthly variables: valid range used to check every file before raw data is deleted
LIMITS = {
    "precip_mm": (-1, 6000),
    "pet_mm": (-60, 4000),  # catches corrupt files only: ERA5-Land itself reaches about 2,230 mm (May 2002), which is unrealistic
    "t2m_c": (-60, 55),
    "sm1": (-1e-6, 1),  # ERA5-Land stores fully dry soil as about -6e-22, a rounding error
    "sm2": (-1e-6, 1),
}
# ECMWF: rain and evaporation in the monthly product are wrong from September 2022 to February 2024.
# The 00:00 field of the "by hour of day" product holds the correct daily totals for these months.
# https://forum.ecmwf.int/t/data-issues-in-lai-tp-and-ssrd-era5-land-monthly-data/11317
# August 2022 is included because an ECMWF reply gives it as the first affected month.
FAULTY_MONTHS = ("2022-08", "2024-02")
# Not assessed: places too cold for crops, and ice or lakes where soil moisture never changes
MIN_WARMEST_MONTH_C = 10
FEATURES = ["spei3", "sm1_z", "sm2_z", "t2m_z"]
MIN_FREE_GB = 5


class Paths:
    """Hourly and monthly sources never share a folder, so results cannot be mixed."""

    def __init__(self, source, data=DATA):
        self.source = source
        self.raw = Path(data) / "raw" / source
        self.monthly = Path(data) / "processed" / source / "monthly_values"
        self.packed = next((p for p in (Path(data) / "input", DATA / "input") if p.exists()), Path(data) / "input")
        self.results = Path(data) / "processed" / source
        self.log = self.results / "download_log.csv"
        for p in (self.raw, self.monthly):
            p.mkdir(parents=True, exist_ok=True)

    def year_file(self, year):
        """Compact yearly copy of the monthly values, India only."""
        return self.packed / f"era5land_{self.source}_{year}.nc"

    def month(self, m):
        return self.monthly / f"era5land_{m}.nc"
