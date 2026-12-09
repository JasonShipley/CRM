#!/usr/bin/env python3
"""The App Store app (ios-app/) is wired to the live site, and ready for Xcode.

No Mac needed: this reads the Capacitor config, the Xcode project's Info.plist,
build settings and images. What it holds:

  * the app opens https://quotes.usemce.com, and tells the site it is the app with
    the same user-agent marker the site looks for (so the proposal page keeps its
    back / Edit / Share PDF bar and the install banner stays away)
  * the microphone has its permission text, or iOS kills the app on the first tap
    of the mic
  * quotes.usemce.com is an app-bound domain, which is what lets the offline page's
    service worker run inside the app
  * the App Store icon is an opaque 1024 PNG, the one thing App Store upload
    refuses outright when it is wrong
  * Capacitor is pinned to an exact version, and the offline page brings the app
    back to the site

    cd renderer && python3 tests/test_ios_wrapper.py
"""
import json
import pathlib
import plistlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "ios-app"
XC = APP / "ios" / "App"
SITE = "https://quotes.usemce.com"
FAILS = []


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}{': ' + str(detail)[:300] if detail else ''}")


def png(path):
    head = path.read_bytes()[:26]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None, None
    return struct.unpack(">II", head[16:24]), head[25]


def main():
    cfg = json.loads((APP / "capacitor.config.json").read_text())
    check("the app id", cfg.get("appId") == "com.usemce.quotes", cfg.get("appId"))
    check("the app name", cfg.get("appName") == "MCE Quotes", cfg.get("appName"))
    check("it opens the live site", cfg.get("server", {}).get("url") == SITE, cfg.get("server"))
    check("and never over plain http", not cfg.get("server", {}).get("cleartext"))
    check("a local page when the site can't be reached",
          (APP / "www" / cfg.get("server", {}).get("errorPath", "-")).exists())
    marker = cfg.get("ios", {}).get("appendUserAgent", "").strip()
    head = (ROOT / "renderer" / "templates" / "_app_head.html").read_text()
    check("it marks itself in the user agent", bool(marker), cfg.get("ios"))
    check("with the marker the site looks for", marker and f"/{marker}/" in head, marker)
    check("navigation stays on app-bound domains",
          cfg.get("ios", {}).get("limitsNavigationsToAppBoundDomains") is True)

    offline = (APP / "www" / "offline.html").read_text()
    check("Try again goes back to the site", f"location.replace('{SITE}/')" in offline)
    for asset in re.findall(r'(?:src="|url\(")([^"]+)"', offline):
        check(f"offline page asset {asset} is bundled", (APP / "www" / asset).exists())
    check("the launch page goes straight to the site",
          f'location.replace("{SITE}/")' in (APP / "www" / "index.html").read_text())

    pkg = json.loads((APP / "package.json").read_text())
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    for name in ("@capacitor/core", "@capacitor/ios", "@capacitor/cli"):
        check(f"{name} is pinned exactly",
              re.fullmatch(r"\d+\.\d+\.\d+", deps.get(name, "")), deps.get(name))
    check("one Capacitor version throughout",
          len({deps.get(n) for n in ("@capacitor/core", "@capacitor/ios", "@capacitor/cli")}) == 1)
    check("the lockfile is committed", (APP / "package-lock.json").exists())

    plist_path = XC / "App" / "Info.plist"
    if not plist_path.exists():
        check("the Xcode project has been generated (npx cap add ios)", False)
    else:
        info = plistlib.loads(plist_path.read_bytes())
        check("microphone permission text",
              "microphone" in info.get("NSMicrophoneUsageDescription", "").lower(),
              info.get("NSMicrophoneUsageDescription"))
        check("quotes.usemce.com is app-bound",
              info.get("WKAppBoundDomains") == ["quotes.usemce.com"], info.get("WKAppBoundDomains"))
        check("the Home Screen name", info.get("CFBundleDisplayName") == "MCE Quotes")
        check("no export-compliance question on each upload",
              info.get("ITSAppUsesNonExemptEncryption") is False)

        pbx = (XC / "App.xcodeproj" / "project.pbxproj").read_text()
        ids = set(re.findall(r"PRODUCT_BUNDLE_IDENTIFIER = ([^;]+);", pbx))
        check("the build uses the same bundle id", ids == {cfg["appId"]}, ids)
        check("version 1.0.0", set(re.findall(r"MARKETING_VERSION = ([^;]+);", pbx)) == {"1.0.0"})
        check("iPhone only", set(re.findall(r"TARGETED_DEVICE_FAMILY = ([^;]+);", pbx)) == {"1"})

        icons = XC / "App" / "Assets.xcassets" / "AppIcon.appiconset"
        listed = json.loads((icons / "Contents.json").read_text())["images"]
        for img in listed:
            size, colour = png(icons / img["filename"])
            check(f"App Store icon {img['filename']} is 1024 square",
                  size == (1024, 1024), size)
            check("and opaque (no alpha channel, or App Store upload refuses it)",
                  colour in (0, 2), colour)
        splash = XC / "App" / "Assets.xcassets" / "Splash.imageset"
        for f in json.loads((splash / "Contents.json").read_text())["images"]:
            check(f"launch image {f['filename']} is there", (splash / f["filename"]).exists())
        story = (XC / "App" / "Base.lproj" / "LaunchScreen.storyboard").read_text()
        check("the launch screen is MCE black, not white", 'red="0.066666' in story)

    if FAILS:
        print(f"ios wrapper: {len(FAILS)} problems")
        for f in FAILS:
            print("  " + f)
        return 1
    print("OK — the App Store app opens quotes.usemce.com as the app, with the mic, "
          "offline page and icon Apple requires.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
