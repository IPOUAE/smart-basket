"""Install the verified Olist files from a locally downloaded public ZIP."""

import argparse
import hashlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from src.safe_paths import new_directory

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs" / "olist_sha256.txt"
DEFAULT_DESTINATION = ROOT / "data" / "raw" / "olist"


def install_data(archive, destination=DEFAULT_DESTINATION):
    expected = dict(line.split()[::-1] for line in MANIFEST.read_text(encoding="ascii").splitlines())
    with ZipFile(archive) as source, new_directory(destination, protected=(ROOT / "data ",)) as staged:
        directory = source.namelist()
        for name, digest in expected.items():
            if directory.count(name) != 1:
                raise ValueError(f"The archive must contain exactly one {name}.")
            check = hashlib.sha256()
            with source.open(name) as stream, (staged / name).open("xb") as output:
                while block := stream.read(1024 * 1024):
                    check.update(block)
                    output.write(block)
            if check.hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {name}. Obtain the reference Olist snapshot.")
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DESTINATION)
    args = parser.parse_args()
    try:
        count = install_data(args.archive, args.output_dir)
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(2, f"{error}\n")
    print(f"Installed {count} verified CSVs.")


if __name__ == "__main__":
    main()
