#!/usr/bin/env python3
"""Build the vendor-quote-sweep Claude skill zip for the org upload.

    python3 skills/vendor-quote-sweep/build_skill.py   -> dist/vendor-quote-sweep.zip

The zip holds SKILL.md and reference/. The Apps Script (apps-script/) is not part
of the skill; people install it from its README. MCE-internal: share the skill
with the claude.ai organization only.
"""
import argparse
import pathlib
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
NAME = "vendor-quote-sweep"
FILES = ["SKILL.md", "reference/vendors.md"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "dist" / f"{NAME}.zip"))
    out = pathlib.Path(ap.parse_args().out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(HERE / f, f"{NAME}/{f}")
    print(out)


if __name__ == "__main__":
    main()
