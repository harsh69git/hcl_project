"""Download the official Cricsheet IPL ball-by-ball dataset (CSV2 format)."""

from __future__ import annotations

import argparse
from pathlib import Path
import zipfile
import requests


CRICSHEET_IPL_URL = "https://cricsheet.org/downloads/ipl_male_csv2.zip"


def download_ipl_dataset(output_dir: Path, force: bool = False) -> Path:
    """Download and extract Cricsheet IPL CSV2 zip into output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    zip_path = output_dir / "ipl_male_csv2.zip"

    if not zip_path.exists() or force:
        print(f"Downloading {CRICSHEET_IPL_URL} -> {zip_path} ...")
        response = requests.get(CRICSHEET_IPL_URL, stream=True, timeout=60)
        response.raise_for_status()
        with zip_path.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
        print(f"Downloaded {zip_path.stat().st_size / (1024 * 1024):.2f} MB")
    else:
        print(f"Using cached archive: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        print(f"Archive contains {len(names)} files.")
        zf.extractall(output_dir)

    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Download IPL dataset from Cricsheet.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory to store downloaded raw CSVs.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if zip exists.",
    )
    args = parser.parse_args()
    download_ipl_dataset(args.output_dir, force=args.force)


if __name__ == "__main__":
    main()
