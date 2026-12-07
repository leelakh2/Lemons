"""Download a raw dataset from a direct Box download link."""

import argparse
import shutil
from pathlib import Path
from urllib.request import urlopen


def download_box(url, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    temp = output.with_name(output.name + ".part")

    print(f"Downloading {output.name} from Box...")

    try:
        with urlopen(url, timeout=120) as response:
            content_type = response.headers.get_content_type()

            if content_type == "text/html":
                raise ValueError(
                    "Box returned an HTML page instead of a file. "
                    "Check the direct download link and permissions."
                )

            with temp.open("wb") as file:
                shutil.copyfileobj(response, file)

        if temp.stat().st_size == 0:
            raise ValueError("Downloaded file is empty.")

        temp.replace(output)

        print(f"Saved to {output}")
        print(f"File size: {output.stat().st_size:,} bytes")

    finally:
        if temp.exists():
            temp.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    download_box(args.url, args.output)