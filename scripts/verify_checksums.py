
"""Verify raw dataset integrity using SHA-256 checksums."""

import hashlib
from pathlib import Path


def calculate_checksum(filepath):
    sha256 = hashlib.sha256()

    with open(filepath, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def verify_checksums(manifest="checksums.txt"):
    failed = False

    with open(manifest, encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            expected, filepath = line.split(maxsplit=1)
            filepath = Path(filepath)

            if not filepath.is_file():
                print(f"MISSING: {filepath}")
                failed = True
                continue

            actual = calculate_checksum(filepath)

            if actual == expected.lower():
                print(f"PASS: {filepath}")
            else:
                print(f"FAIL: {filepath}")
                print(f"  Expected: {expected}")
                print(f"  Actual:   {actual}")
                failed = True

    if failed:
        raise SystemExit("Data integrity verification failed.")

    print("All data integrity checks passed.")


if __name__ == "__main__":
    verify_checksums()