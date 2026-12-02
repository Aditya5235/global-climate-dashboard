import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

# Project paths
ROOT_DIR = Path(__file__).resolve().parent
EDA_DIR = ROOT_DIR / "notebooks" / "eda"
RAW_DIR = ROOT_DIR / "data" / "raw"


def execute_eda_notebooks():

    notebooks = sorted(EDA_DIR.rglob("*.ipynb"))

    # Ignore Jupyter checkpoint files
    notebooks = [
        nb for nb in notebooks
        if ".ipynb_checkpoints" not in nb.parts
    ]

    if not notebooks:
        raise FileNotFoundError("No EDA notebooks found.")

    print(f"Found {len(notebooks)} notebooks.")

    for notebook in notebooks:

        print(f"Executing: {notebook.name}")

        subprocess.run(
            [
                sys.executable,
                "-m", "nbconvert",
                "--to", "notebook",
                "--execute",
                "--inplace",
                str(notebook)
            ],
            cwd=notebook.parent,
            check=True
        )

    print("All EDA notebooks executed successfully.")


def update_metadata():

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    metadata = {
        "last_updated": datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).strftime("%d %B %Y, %I:%M %p"),
        "timezone": "Asia/Kolkata"
    }

    metadata_path = RAW_DIR / "metadata.json"

    with open(metadata_path, "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4)

    print("Metadata updated successfully.")


if __name__ == "__main__":

    execute_eda_notebooks()
    update_metadata()