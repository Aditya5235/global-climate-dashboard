# ```python
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

# Project root
ROOT_DIR = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT_DIR))

from src.api.CO2_emission import co2_emission
from src.api.NOAA_atmos_co2 import atmospheric_co2
from src.api.Renew_eng_consumption import renew_eng_consum
from src.api.gistemp_fetch import gistemp_fetch
from src.api.world_bank_Precipitation import get_precipitation
from src.api.Country_classification import get_country_classification


RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
REFERENCE_DIR = ROOT_DIR / "data" / "reference"

for folder in [RAW_DIR, PROCESSED_DIR, REFERENCE_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


def save_parquet(df, filename):

    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError(f"{filename}: Empty or invalid dataset")

    temp_path = PROCESSED_DIR / f"{filename}.tmp"
    final_path = PROCESSED_DIR / filename

    df.to_parquet(temp_path, index=False)
    temp_path.replace(final_path)

    logger.info("Saved %s | Shape: %s", filename, df.shape)


def update_datasets():

    successful_updates = []

    # 1. CO2 emissions
    logger.info("Updating CO2 emissions...")

    co2_df, co2_metadata = co2_emission()

    save_parquet(
        co2_df,
        "co2_emission_clean.parquet"
    )

    successful_updates.append("CO2 emissions")


    # 2. Atmospheric CO2
    logger.info("Updating atmospheric CO2...")

    atmos_df, atmos_metadata = atmospheric_co2()

    save_parquet(
        atmos_df,
        "Atmos_CO2_clean.parquet"
    )

    successful_updates.append("Atmospheric CO2")


    # 3. Renewable energy
    logger.info("Updating renewable energy...")

    renewable_df, renewable_metadata = renew_eng_consum()

    save_parquet(
        renewable_df,
        "renewable_energy_clean.parquet"
    )

    successful_updates.append("Renewable energy")


    # 4. Temperature anomaly
    logger.info("Updating temperature anomaly...")

    temperature_df = gistemp_fetch()

    save_parquet(
        temperature_df,
        "clean_tempAnomaly.parquet"
    )

    successful_updates.append("Temperature anomaly")


    # 5. Precipitation
    logger.info("Updating precipitation...")

    precipitation_df = get_precipitation()

    save_parquet(
        precipitation_df,
        "precipitation.parquet"
    )

    successful_updates.append("Precipitation")


    # 6. Country classification
    logger.info("Updating country classification...")

    classification_df = get_country_classification()

    classification_path = REFERENCE_DIR / "country_classification.csv"
    temp_path = REFERENCE_DIR / "country_classification.tmp"

    classification_df.to_csv(temp_path, index=False)
    temp_path.replace(classification_path)

    successful_updates.append("Country classification")


    # Update metadata only after successful completion
    metadata = {
        "last_updated": datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).strftime("%d %B %Y, %I:%M %p"),
        "timezone": "Asia/Kolkata",
        "updated_datasets": successful_updates
    }

    metadata_path = RAW_DIR / "metadata.json"

    with open(metadata_path, "w") as file:
        json.dump(metadata, file, indent=4)

    logger.info("All datasets updated successfully.")


if __name__ == "__main__":

    try:
        update_datasets()

    except Exception:
        logger.exception("Climate data update failed.")
        sys.exit(1)
# ```py