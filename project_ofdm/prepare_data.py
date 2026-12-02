"""Join the upstream split ZIP without unpacking its 1.5 GB of text."""

import argparse
from pathlib import Path
import shutil
import zipfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Path to cloned OFDM_DNN repository")
    parser.add_argument("--out", default="data/H_dataset.zip")
    args = parser.parse_args()
    parts = sorted((Path(args.source) / "H_dataset").glob("H_dataset.zip.*"))
    if len(parts) != 4:
        raise ValueError(f"Expected four ZIP parts, found {len(parts)}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as destination:
        for part in parts:
            with part.open("rb") as source:
                shutil.copyfileobj(source, destination)
    with zipfile.ZipFile(out) as archive:
        for index in range(1, 401):
            archive.getinfo(f"H_dataset/{index}.txt")
    print(f"Ready: {out}")


if __name__ == "__main__":
    main()
