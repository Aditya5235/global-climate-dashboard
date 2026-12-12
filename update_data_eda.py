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

# Notebook timeout: 20 minutes
NOTEBOOK_TIMEOUT = 1200


def execute_eda_notebooks():

    notebooks = sorted(EDA_DIR.rglob("*.ipynb"))

    # Ignore Jupyter checkpoint files
    notebooks = [
        nb for nb in notebooks
        if ".ipynb_checkpoints" not in nb.parts
    ]

    if not notebooks:
        raise FileNotFoundError(
            "No EDA notebooks found."
        )

    print(f"Found {len(notebooks)} notebooks.")

    successful = []
    failed = []

    for notebook in notebooks:

        print(f"\nExecuting: {notebook.name}")

        try:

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
                check=True,
                timeout=NOTEBOOK_TIMEOUT
            )

            print(f"SUCCESS: {notebook.name}")

            successful.append(notebook.name)

        except subprocess.TimeoutExpired:

            print(
                f"WARNING: {notebook.name} "
                "exceeded execution timeout. Skipping."
            )

            failed.append(notebook.name)

        except subprocess.CalledProcessError as error:

            print(
                f"WARNING: {notebook.name} failed. "
                f"Error: {error}"
            )

            failed.append(notebook.name)

            print("Proceeding to the next notebook...")

    # Execution summary
    print("\n" + "=" * 45)
    print("EDA EXECUTION SUMMARY")
    print("=" * 45)

    print(f"Total notebooks: {len(notebooks)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")

    if failed:

        print("\nFailed notebooks:")

        for name in failed:
            print(f" - {name}")

    print("\nNotebook execution completed.")

    return {
        "successful": successful,
        "failed": failed,
        "total": len(notebooks)
    }


def update_metadata(results):

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    metadata_path = RAW_DIR / "metadata.json"

    # Preserve existing metadata
    if metadata_path.exists():

        with open(
            metadata_path,
            "r",
            encoding="utf-8"
        ) as file:

            metadata = json.load(file)

    else:
        metadata = {}

    current_time = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).strftime("%d %B %Y, %I:%M %p")

    metadata["last_attempted"] = current_time
    metadata["timezone"] = "Asia/Kolkata"

    metadata["status"] = (
        "success"
        if not results["failed"]
        else "partial_success"
    )

    metadata["successful_notebooks"] = results["successful"]
    metadata["failed_notebooks"] = results["failed"]

    # Update last_updated only if everything succeeds
    if not results["failed"]:

        metadata["last_updated"] = current_time

    with open(
        metadata_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4
        )

    print("\nMetadata updated successfully.")


if __name__ == "__main__":

    results = execute_eda_notebooks()

    update_metadata(results)

    print("\nPipeline execution finished.")

    if results["failed"]:
        sys.exit(1)