#!/usr/bin/env python3
"""Prepare Simplified Chinese resources before building SideStore.

The reviewed translation dictionary comes from the SideStoreTranslator release
(dompling/LC-SS-widget-export). supplement.json carries the extra entries merged
from the earlier localization work plus Interface Builder translations.
"""
import hashlib
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DICT_SHA256 = "5b4144e97f2eb6386cc3293e8fc0acfcb35dfa55538bae4f53a0bb9bea37d6ff"
DICT_URLS = [
    "https://raw.githubusercontent.com/dompling/LC-SS-widget-export/feat/sidestore-translator/SideStoreTranslator/zh-Hans.json",
    "https://github.com/dompling/LC-SS-widget-export/releases/download/sidestore-translator-settings-20261116-163605/zh-Hans.json",
]
LITEHOOK_COMMIT = "a7e9f599d7f0b3d77008ad62bf10cb10dab6eca9"
LITEHOOK_BASE = "https://raw.githubusercontent.com/LiveContainer/litehook/" + LITEHOOK_COMMIT
LITEHOOK_FILES = ["src/litehook.c", "src/litehook.h", "external/include/dyld_cache_format.h", "external/include/fixup-chains.h"]


def fetch(url, expected_sha=None):
    req = urllib.request.Request(url, headers={"User-Agent": "SideStore-zh-Hans-build"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    if expected_sha and hashlib.sha256(data).hexdigest() != expected_sha:
        raise SystemExit("sha256 mismatch: " + url)
    return data


def escape(value):
    return (value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            .replace("\r", "\\r").replace("\t", "\\t"))


def write_strings(path, items, header=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if header:
        lines += ["/* " + header + " */", ""]
    for key in sorted(items):
        lines.append('"{0}" = "{1}";'.format(escape(key), escape(items[key])))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote {} ({} entries)".format(path.relative_to(ROOT), len(items)))


def load_dictionary():
    last_error = None
    for url in DICT_URLS:
        try:
            return json.loads(fetch(url, DICT_SHA256).decode("utf-8"))["translations"]
        except Exception as exc:  # try next mirror
            last_error = exc
    raise SystemExit("cannot download translation dictionary: {}".format(last_error))


def ib_entries(path):
    tree = ET.parse(path)
    result = {}
    for element in tree.iter():
        oid = element.get("id")
        if not oid:
            continue
        for attr in ("text", "title", "placeholder", "prompt"):
            value = element.get(attr)
            if value and value.strip():
                result["{}.{}".format(oid, attr)] = value
        for child in element:
            if child.tag == "state" and child.get("title"):
                key = child.get("key") or "normal"
                suffix = {"normal": "normalTitle", "selected": "selectedTitle",
                          "disabled": "disabledTitle", "highlighted": "highlightedTitle"}.get(key, key + "Title")
                result["{}.{}".format(oid, suffix)] = child.get("title")
            if child.tag == "string" and child.get("key") in ("text", "title", "placeholder", "prompt"):
                text = child.text or ""
                if text.strip():
                    result["{}.{}".format(oid, child.get("key"))] = text.strip()
    return result


def translate_interface_elements(root, table):
    changed = False
    for element in root.iter():
        oid = element.get("id")
        if not oid:
            continue
        for attr in ("text", "title", "placeholder", "prompt"):
            key = "{}.{}".format(oid, attr)
            if table.get(key) and element.get(attr) != table[key]:
                element.set(attr, table[key])
                changed = True
        for child in element:
            if child.tag == "state":
                key = child.get("key") or "normal"
                suffix = {"normal": "normalTitle", "selected": "selectedTitle",
                          "disabled": "disabledTitle", "highlighted": "highlightedTitle"}.get(key, key + "Title")
                k = "{}.{}".format(oid, suffix)
                if table.get(k) and child.get("title") != table[k]:
                    child.set("title", table[k])
                    changed = True
            if child.tag == "string" and child.get("key") in ("text", "title", "placeholder", "prompt"):
                k = "{}.{}".format(oid, child.get("key"))
                if table.get(k) and (child.text or "").strip() != table[k].strip():
                    child.text = table[k]
                    changed = True
    return changed


def write_interface_builder(ib_table):
    written = 0
    for base, dirs, files in os.walk(ROOT / "AltStore"):
        dirs[:] = [d for d in dirs if d not in ("tvOS", "zh-Hans.lproj")]
        if "/tvOS" in base:
            continue
        for name in sorted(files):
            if not name.endswith((".storyboard", ".xib")):
                continue
            src = Path(base) / name
            stem = name.rsplit(".", 1)[0]
            table = ib_table.get(stem + ".strings", {})
            if not table:
                continue
            tree = ET.parse(src)
            if not translate_interface_elements(tree.getroot(), table):
                continue
            dest_dir = src.parent / "zh-Hans.lproj"
            dest_dir.mkdir(parents=True, exist_ok=True)
            old = dest_dir / (stem + ".strings")
            if old.exists():
                old.unlink()
            tree.write(dest_dir / name, encoding="UTF-8", xml_declaration=True)
            written += 1
    for base, _, files in os.walk(ROOT / "AltStore"):
        if "zh-Hans.lproj" in base:
            for name in files:
                if name.endswith(".strings") and name not in ("Localizable.strings", "InfoPlist.strings"):
                    (Path(base) / name).unlink()
    print("localized interface builder files written:", written)



def patch_sources_title():
    path = ROOT / "AltStore" / "Sources" / "SourcesViewController.swift"
    text = path.read_text(encoding="utf-8")
    old = 'navigationItem.title = "Sources"'
    new = 'navigationItem.title = NSLocalizedString("Sources", comment: "")'
    if old in text:
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        print("patched SourcesViewController title")

def patch_pbxproj():
    path = ROOT / "AltStore.xcodeproj" / "project.pbxproj"
    text = path.read_text(encoding="utf-8")
    if '"zh-Hans",' in text:
        print("knownRegions already contains zh-Hans")
        return
    old = "\t\t\tknownRegions = (\n\t\t\t\ten,\n\t\t\t\tBase,\n\t\t\t);"
    new = "\t\t\tknownRegions = (\n\t\t\t\ten,\n\t\t\t\tBase,\n\t\t\t\t\"zh-Hans\",\n\t\t\t);"
    if text.count(old) != 1:
        raise SystemExit("knownRegions block not found")
    path.write_text(text.replace(old, new), encoding="utf-8")
    print("patched knownRegions")


def fetch_litehook():
    dest = ROOT / "AltStore" / "Localization"
    dest.mkdir(parents=True, exist_ok=True)
    for rel in LITEHOOK_FILES:
        target = dest / Path(rel).name
        if target.exists() and target.stat().st_size > 0:
            continue
        target.write_bytes(fetch(LITEHOOK_BASE + "/" + rel))
        print("wrote", target.relative_to(ROOT), target.stat().st_size)


def main():
    supplement = json.loads((HERE / "supplement.json").read_text(encoding="utf-8"))
    translations = load_dictionary()
    translations.update(supplement["translations"])
    write_strings(ROOT / "Shared" / "zh-Hans.lproj" / "Localizable.strings", translations,
                  "SideStore Simplified Chinese (zh-Hans) localization")
    en = ROOT / "Shared" / "en.lproj" / "Localizable.strings"
    en.parent.mkdir(parents=True, exist_ok=True)
    en.write_text("/* English uses the source strings as-is. */\n", encoding="utf-8")
    write_strings(ROOT / "Shared" / "zh-Hans.lproj" / "InfoPlist.strings", supplement["infoPlist"],
                  "SideStore InfoPlist localization")
    write_strings(ROOT / "SideBackup" / "zh-Hans.lproj" / "Localizable.strings", supplement["sideBackup"],
                  "SideBackup Simplified Chinese localization")
    en = ROOT / "SideBackup" / "en.lproj" / "Localizable.strings"
    en.parent.mkdir(parents=True, exist_ok=True)
    en.write_text("/* English uses the source strings as-is. */\n", encoding="utf-8")
    write_interface_builder(supplement["interfaceBuilder"])
    patch_pbxproj()
    patch_sources_title()
    fetch_litehook()
    print("prepare done: {} translations".format(len(translations)))


if __name__ == "__main__":
    main()