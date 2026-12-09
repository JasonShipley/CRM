#!/usr/bin/env python3
"""The two email sweeps and the docs agree on where quotes go and who sends them.

The Claude skill (skills/vendor-quote-sweep/SKILL.md), the Apps Script
(apps-script/Code.gs) and docs/vendor-quotes.md are written by hand and installed
separately. If they drift, quotes land in the wrong folder or a vendor is swept by
one and missed by the other. What it holds:

  * one folder ID everywhere
  * every vendor domain in the Apps Script is in the skill's vendor list, and back
  * the skill's frontmatter is valid and it never claims to send, forward or delete
  * the Apps Script parses, has setup/stop/sweep, only labels mail, and reads quote
    numbers from both the sweep's names and the folder's older vendor names
  * the skill zip builds with the files the skill points to

    cd renderer && python3 tests/test_vendor_sweep.py
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "vendor-quote-sweep"
FOLDER = "1f1EIKV_1crhplBBK326tjPY1-bFTDVjS"
FAILS = []


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}{': ' + str(detail)[:300] if detail else ''}")


def main():
    skill = (SKILL / "SKILL.md").read_text()
    vendors_md = (SKILL / "reference" / "vendors.md").read_text()
    code = (SKILL / "apps-script" / "Code.gs").read_text()
    docs = (ROOT / "docs" / "vendor-quotes.md").read_text()

    # 1. one folder
    for label, text in (("skill", skill), ("Apps Script", code), ("docs", docs)):
        ids = set(re.findall(r"1[A-Za-z0-9_\-]{32}", text))
        check(f"the {label} points at the Vendor Quotes folder", ids == {FOLDER}, ids)

    # 2. one vendor list
    script_domains = set(re.findall(r"'([a-z0-9.\-]+\.[a-z]+)':\s*'", code))
    table = vendors_md.split("## Not vendors")[0]
    listed = set(re.findall(r"\b([a-z0-9\-]+\.(?:com|us|net|ca))\b", table))
    check("the Apps Script has vendors", len(script_domains) >= 15, script_domains)
    check("every Apps Script vendor is in vendors.md", script_domains <= listed,
          script_domains - listed)
    check("every vendors.md vendor is in the Apps Script", listed <= script_domains,
          listed - script_domains)
    not_vendors = set(re.findall(r"\(([a-z0-9\-]+\.com)\)", vendors_md.split("## Not vendors")[1]))
    check("no customer or dealer is swept", not (not_vendors & script_domains),
          not_vendors & script_domains)

    # 3. the skill
    front = re.match(r"---\nname: ([a-z\-]+)\ndescription: (.+?)\n---\n", skill, re.S)
    check("SKILL.md has name and description frontmatter", front, skill[:120])
    check("named vendor-quote-sweep", front and front.group(1) == "vendor-quote-sweep")
    check("the description says it never sends", front and "Never replies, forwards, deletes"
          in front.group(2))
    check("it labels instead of archiving", "Vendor Quote Saved" in skill
          and "Never reply, forward, send, delete, archive" in skill)
    check("it never touches sharing", "never change its" in skill)

    # 4. the Apps Script
    for fn in ("function setup(", "function stop(", "function sweep("):
        check(f"Code.gs has {fn[9:-1]}", fn in code)
    check("it only reads mail and adds the label",
          not re.search(r"\.(sendEmail|forward|reply|replyAll|moveToTrash|moveToArchive|"
                        r"markRead|createDraft)\(", code))
    check("it labels the same as the skill", "var LABEL = 'Vendor Quote Saved'" in code)
    node = shutil.which("node")
    if node:
        with tempfile.TemporaryDirectory() as d:
            js = pathlib.Path(d) / "Code.js"
            js.write_text(code)
            r = subprocess.run([node, "--check", str(js)], capture_output=True, text=True)
            check("Code.gs parses", r.returncode == 0, r.stderr)
            probe = pathlib.Path(d) / "probe.js"
            probe.write_text(
                "const fs=require('fs'),vm=require('vm');const c={console};vm.createContext(c);"
                f"vm.runInContext(fs.readFileSync({str(js)!r},'utf8'),c);"
                "const q=vm.runInContext('quoteNumber_',c),v=vm.runInContext('vendorFor_',c);"
                "console.log(JSON.stringify([q('PRAIRIE STATES FOR MIDWEST CUSTOM SHIPLEY_KT100126082900.pdf'),"
                "q('2026-10-01 Prater KT100126082900 - PAV-14 airlock.pdf'),q('SCC H51980CK.docx'),"
                "v('Jeff <jeff@prairiestatesind.com>'),v('a@rjtide.com'),"
                "q('QE-675 Vibrator- Quotation Attached!'),v('team@swmill.com')]))")
            out = subprocess.run([node, str(probe)], capture_output=True, text=True).stdout
            check("it reads quote numbers and vendors the way the folder names them",
                  out.strip() == '["KT100126082900","KT100126082900","H51980CK","Prater",null,"",null]',
                  out)

    # 5. the zip
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / "s.zip"
        subprocess.run([sys.executable, str(SKILL / "build_skill.py"), "--out", str(out)],
                       check=True, capture_output=True)
        names = set(zipfile.ZipFile(out).namelist())
        check("the zip carries the skill and its vendor list",
              names == {"vendor-quote-sweep/SKILL.md",
                        "vendor-quote-sweep/reference/vendors.md"}, names)
        check("everything SKILL.md points to is in the zip",
              all(f"vendor-quote-sweep/{p}" in names
                  for p in re.findall(r"`(reference/[a-z_\-]+\.md)`", skill)))

    if FAILS:
        print(f"vendor sweep: {len(FAILS)} problems")
        for f in FAILS:
            print("  " + f)
        return 1
    print("OK — the Claude sweep, the Apps Script and the docs share one folder and one "
          "vendor list, and only ever read and label mail.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
