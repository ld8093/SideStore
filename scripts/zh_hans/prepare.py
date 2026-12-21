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


try:
    import opencc
except ImportError:
    raise SystemExit("opencc is required: python3 -m pip install opencc-python-reimplemented==0.1.7")

_HANT_CONVERTER = opencc.OpenCC("s2twp")
_HANT_CACHE = {}


def to_hant(value, hant_map=None):
    converted = _HANT_CACHE.get(value)
    if converted is None:
        converted = _HANT_CONVERTER.convert(value)
        _HANT_CACHE[value] = converted
    return converted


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
    written = {"zh-Hans": 0, "zh-Hant": 0}
    for base, dirs, files in os.walk(ROOT / "AltStore"):
        dirs[:] = [d for d in dirs if d != "tvOS" and not d.endswith(".lproj")]
        if "tvOS" in Path(base).parts:
            continue
        for name in sorted(files):
            if not name.endswith((".storyboard", ".xib")):
                continue
            src = Path(base) / name
            stem = name.rsplit(".", 1)[0]
            table = ib_table.get(stem + ".strings", {})
            if not table:
                continue
            for language, converter in (("zh-Hans", lambda v: v), ("zh-Hant", lambda v: to_hant(v))):
                tree = ET.parse(src)
                converted_table = {key: converter(value) for key, value in table.items()}
                if not translate_interface_elements(tree.getroot(), converted_table):
                    continue
                dest_dir = src.parent / (language + ".lproj")
                dest_dir.mkdir(parents=True, exist_ok=True)
                old = dest_dir / (stem + ".strings")
                if old.exists():
                    old.unlink()
                tree.write(dest_dir / name, encoding="UTF-8", xml_declaration=True)
                written[language] += 1
    for base, _, files in os.walk(ROOT / "AltStore"):
        path = Path(base)
        if "tvOS" in path.parts or not path.name.endswith(".lproj"):
            continue
        for name in files:
            if name.endswith(".strings") and name not in ("Localizable.strings", "InfoPlist.strings"):
                (path / name).unlink()
    print("localized interface builder files written: zh-Hans={}, zh-Hant={}".format(written["zh-Hans"], written["zh-Hant"]))


def patch_settings_storyboard():
    path = ROOT / "AltStore" / "Settings" / "Settings.storyboard"
    text = path.read_text(encoding="utf-8")
    if "Lc1-Ce-001" in text:
        return
    start = text.index('<tableViewSection id="RpS-Hn-sQU">')
    end = text.index("</tableViewSection>", start) + len("</tableViewSection>")
    section = text[start:end]
    old_style = """                                            <userDefinedRuntimeAttribute type="number" keyPath="style">
                                                <integer key="value" value="0"/>
                                            </userDefinedRuntimeAttribute>
                                            <userDefinedRuntimeAttribute type="boolean" keyPath="isSelectable" value="YES"/>
"""
    new_style = """                                            <userDefinedRuntimeAttribute type="number" keyPath="style">
                                                <integer key="value" value="1"/>
                                            </userDefinedRuntimeAttribute>
                                            <userDefinedRuntimeAttribute type="boolean" keyPath="isSelectable" value="YES"/>
"""
    if section.count(old_style) != 1:
        raise SystemExit("unexpected DISPLAY section layout")
    section = section.replace(old_style, new_style, 1)
    new_cell = """                                    <tableViewCell clipsSubviews="YES" contentMode="scaleToFill" preservesSuperviewLayoutMargins="YES" selectionStyle="default" indentationWidth="10" rowHeight="51" id="Lc1-Ce-001" customClass="InsetGroupTableViewCell" customModule="SideStore" customModuleProvider="target">
                                        <rect key="frame" x="0.0" y="431.0" width="402" height="51"/>
                                        <autoresizingMask key="autoresizingMask"/>
                                        <tableViewCellContentView key="contentView" opaque="NO" clipsSubviews="YES" multipleTouchEnabled="YES" contentMode="center" preservesSuperviewLayoutMargins="YES" insetsLayoutMarginsFromSafeArea="NO" tableViewCell="Lc1-Ce-001" id="Lc1-Cv-001">
                                            <rect key="frame" x="0.0" y="0.0" width="402" height="51"/>
                                            <autoresizingMask key="autoresizingMask"/>
                                            <subviews>
                                                <label opaque="NO" userInteractionEnabled="NO" contentMode="left" horizontalHuggingPriority="251" verticalHuggingPriority="251" text="Language" textAlignment="natural" lineBreakMode="tailTruncation" baselineAdjustment="alignBaselines" adjustsFontSizeToFit="NO" translatesAutoresizingMaskIntoConstraints="NO" id="Lc1-Lb-001">
                                                    <rect key="frame" x="30" y="15.333333333333334" width="75" height="20.333333333333329"/>
                                                    <fontDescription key="fontDescription" type="boldSystem" pointSize="17"/>
                                                    <color key="textColor" white="1" alpha="1" colorSpace="custom" customColorSpace="genericGamma22GrayColorSpace"/>
                                                    <nil key="highlightedColor"/>
                                                </label>
                                                <imageView clipsSubviews="YES" userInteractionEnabled="NO" contentMode="scaleAspectFit" horizontalHuggingPriority="251" verticalHuggingPriority="251" translatesAutoresizingMaskIntoConstraints="NO" id="Lc1-Iv-001">
                                                    <rect key="frame" x="356.33333333333331" y="14.333333333333334" width="15.666666666666686" height="22.333333333333329"/>
                                                    <imageReference key="image" image="chevron.right" catalog="system" symbolScale="large"/>
                                                </imageView>
                                            </subviews>
                                            <constraints>
                                                <constraint firstAttribute="trailingMargin" secondItem="Lc1-Iv-001" secondAttribute="trailing" id="Lc1-C1-001"/>
                                                <constraint firstItem="Lc1-Iv-001" firstAttribute="centerY" secondItem="Lc1-Cv-001" secondAttribute="centerY" id="Lc1-C2-001"/>
                                                <constraint firstItem="Lc1-Lb-001" firstAttribute="leading" secondItem="Lc1-Cv-001" secondAttribute="leadingMargin" id="Lc1-C3-001"/>
                                                <constraint firstItem="Lc1-Lb-001" firstAttribute="centerY" secondItem="Lc1-Cv-001" secondAttribute="centerY" id="Lc1-C4-001"/>
                                            </constraints>
                                        </tableViewCellContentView>
                                        <color key="backgroundColor" white="1" alpha="0.14999999999999999" colorSpace="custom" customColorSpace="genericGamma22GrayColorSpace"/>
                                        <edgeInsets key="layoutMargins" top="8" left="30" bottom="8" right="30"/>
                                        <userDefinedRuntimeAttributes>
                                            <userDefinedRuntimeAttribute type="number" keyPath="style">
                                                <integer key="value" value="3"/>
                                            </userDefinedRuntimeAttribute>
                                            <userDefinedRuntimeAttribute type="boolean" keyPath="isSelectable" value="YES"/>
                                        </userDefinedRuntimeAttributes>
                                    </tableViewCell>
"""
    insert_pos = section.rindex("                                </cells>")
    section = section[:insert_pos] + new_cell + section[insert_pos:]
    text = text[:start] + section + text[end:]
    path.write_text(text, encoding="utf-8")
    ET.fromstring(text)
    print("patched Settings.storyboard language row")


def patch_sources_title():
    path = ROOT / "AltStore" / "Sources" / "SourcesViewController.swift"
    text = path.read_text(encoding="utf-8")
    old = 'navigationItem.title = "Sources"'
    new = 'navigationItem.title = NSLocalizedString("Sources", comment: "")'
    if old in text:
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        print("patched SourcesViewController title")

def patch_pbxproj():
    import re

    path = ROOT / "AltStore.xcodeproj" / "project.pbxproj"
    text = path.read_text(encoding="utf-8")
    regions = []
    for region in ("en", "Base", "zh-Hans", "zh-Hant"):
        value = region if region in ("en", "Base") else '"{}"'.format(region)
        if value not in regions:
            regions.append(value)
    block = "\t\t\tknownRegions = (\n" + "".join("\t\t\t\t{},\n".format(r) for r in regions) + "\t\t\t);"
    pattern = r"\t\t\tknownRegions = \(\n.*?\t\t\t\);"
    if not re.search(pattern, text, re.S):
        raise SystemExit("knownRegions block not found")
    new_text = re.sub(pattern, block, text, count=1, flags=re.S)

    # The 11 iOS base IB files are moved into en.lproj by finalize_zh_hans.py.
    # Drop their explicit iOS platform-filter entries so Xcode does not expect
    # a root-level base file and compiles only the localized variants.
    supplement = json.loads((HERE / "supplement.json").read_text(encoding="utf-8"))
    ib_table = supplement["interfaceBuilder"]
    removed = 0
    for base, dirs, files in os.walk(ROOT / "AltStore"):
        dirs[:] = [d for d in dirs if d != "tvOS" and not d.endswith(".lproj")]
        if "tvOS" in Path(base).parts:
            continue
        for name in sorted(files):
            if not name.endswith((".storyboard", ".xib")):
                continue
            stem = name.rsplit(".", 1)[0]
            if (stem + ".strings") not in ib_table:
                continue
            rel = (Path(base) / name).relative_to(ROOT / "AltStore").as_posix()
            variants = [re.escape(rel)]
            if " " in rel:
                variants.append('"' + re.escape(rel) + '"')
            entry = re.compile(r"\t\t\t\t(?:" + "|".join(variants) + r") = \(\n\t\t\t\t\tios,\n\t\t\t\t\);\n")
            new_text, count = entry.subn("", new_text)
            removed += count
    print("removed base iOS IB platform filters:", removed)
    if removed != 11:
        raise SystemExit("expected to remove 11 base iOS IB platform filters, removed {}".format(removed))

    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
        print("patched knownRegions: " + ", ".join(regions))


def patch_info_plist_localizations():
    path = ROOT / "AltStore" / "Info.plist"
    text = path.read_text(encoding="utf-8")
    if "CFBundleLocalizations" in text:
        return
    old = "<key>CFBundleDevelopmentRegion</key>\n\t<string>$(DEVELOPMENT_LANGUAGE)</string>"
    new = old + ("\n\t<key>CFBundleLocalizations</key>\n\t<array>\n"
                 "\t\t<string>en</string>\n\t\t<string>zh-Hans</string>\n\t\t<string>zh-Hant</string>\n\t</array>")
    if text.count(old) != 1:
        raise SystemExit("CFBundleDevelopmentRegion block not found")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("patched Info.plist CFBundleLocalizations")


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
    translations_hant = {key: to_hant(value) for key, value in translations.items()}
    write_strings(ROOT / "Shared" / "zh-Hans.lproj" / "Localizable.strings", translations,
                  "SideStore Simplified Chinese (zh-Hans) localization")
    write_strings(ROOT / "Shared" / "zh-Hant.lproj" / "Localizable.strings", translations_hant,
                  "SideStore Traditional Chinese (zh-Hant) localization")
    en = ROOT / "Shared" / "en.lproj" / "Localizable.strings"
    en.parent.mkdir(parents=True, exist_ok=True)
    en.write_text("/* English uses the source strings as-is. */\n", encoding="utf-8")
    write_strings(ROOT / "Shared" / "zh-Hans.lproj" / "InfoPlist.strings", supplement["infoPlist"],
                  "SideStore InfoPlist localization")
    info_plist_hant = {key: to_hant(value) for key, value in supplement["infoPlist"].items()}
    write_strings(ROOT / "Shared" / "zh-Hant.lproj" / "InfoPlist.strings", info_plist_hant,
                  "SideStore InfoPlist localization")
    write_strings(ROOT / "SideBackup" / "zh-Hans.lproj" / "Localizable.strings", supplement["sideBackup"],
                  "SideBackup Simplified Chinese localization")
    side_backup_hant = {key: to_hant(value) for key, value in supplement["sideBackup"].items()}
    write_strings(ROOT / "SideBackup" / "zh-Hant.lproj" / "Localizable.strings", side_backup_hant,
                  "SideBackup Traditional Chinese localization")
    en = ROOT / "SideBackup" / "en.lproj" / "Localizable.strings"
    en.parent.mkdir(parents=True, exist_ok=True)
    en.write_text("/* English uses the source strings as-is. */\n", encoding="utf-8")
    patch_settings_storyboard()
    write_interface_builder(supplement["interfaceBuilder"])
    patch_pbxproj()
    patch_info_plist_localizations()
    patch_sources_title()
    fetch_litehook()
    print("prepare done: {} translations, {} Traditional translations".format(len(translations), len(translations_hant)))


if __name__ == "__main__":
    main()