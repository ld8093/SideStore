#!/usr/bin/env python3
"""Finalize trilingual resources after prepare.py.

The storyboards/xibs are stored directly in synchronized groups (not in
Base.lproj), so UIKit would load their compiled root copies regardless of
the selected language. Move the English source files into en.lproj and keep
the translated copies in zh-Hans.lproj / zh-Hant.lproj so UIKit can pick the
right variant from AppleLanguages. Also localize remote News cards through
NSLocalizedString and patch a few hardcoded alerts.
"""
import json
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

EXTRA_TRANSLATIONS = {
    "Welcome to SideStore!": "欢迎使用 SideStore！",
    "Check out the Documentation for more info": "查看文档了解更多信息",
    "Proceed with Caution!": "请谨慎操作！",
    "SideStore is currently pre-release software. Expect bugs, and please report them": "SideStore 目前仍为预发布软件，可能出现问题，请及时反馈。",
    "Error 0xe8008024 / 0xe8008018": "错误 0xe8008024 / 0xe8008018",
    "We are aware of the issue and actively investigating it!": "我们已了解此问题，正在积极排查！",
    "SideStore 0.6.4": "SideStore 0.6.4 版本发布",
    "⚠️ A new version has released with new stability improvements, tap for more info!": "⚠️ 新版本已发布，带来了稳定性改进，点击了解更多！",
    "The grouped sidebar didn't work on the last launch (a crash or empty content), so it was switched off and flat tabs are used. Drag-to-reorder in the sidebar is unavailable.": "上次启动时分组侧边栏未能正常工作（崩溃或内容为空），因此已自动关闭并改用普通标签栏。侧边栏拖动排序暂不可用。",
}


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


def localize_base_ib():
    supplement = json.loads((HERE / "supplement.json").read_text(encoding="utf-8"))
    ib_table = supplement["interfaceBuilder"]
    moved = 0
    for base, dirs, files in os.walk(ROOT / "AltStore"):
        dirs[:] = [d for d in dirs if d != "tvOS" and not d.endswith(".lproj")]
        if "tvOS" in Path(base).parts:
            continue
        for name in sorted(files):
            if not name.endswith((".storyboard", ".xib")):
                continue
            src = Path(base) / name
            stem = name.rsplit(".", 1)[0]
            if (stem + ".strings") not in ib_table:
                continue
            if not src.exists():
                continue
            en_dir = src.parent / "en.lproj"
            en_dir.mkdir(parents=True, exist_ok=True)
            dest = en_dir / name
            shutil.copyfile(src, dest)
            src.unlink()
            moved += 1
            print("moved English IB resource to", dest.relative_to(ROOT))
    for language in ("en", "zh-Hans", "zh-Hant"):
        count = 0
        for pattern in ("*.storyboard", "*.xib"):
            for path in (ROOT / "AltStore").rglob(pattern):
                if path.parent.name == language + ".lproj" and "tvOS" not in path.parts:
                    count += 1
        print("{} localized IB resources: {}".format(language, count))
        if count == 0:
            raise SystemExit("missing {} localized IB resources".format(language))
    removed = 0
    for base, _, files in os.walk(ROOT / "AltStore"):
        path = Path(base)
        if "tvOS" in path.parts or not path.name.endswith(".lproj"):
            continue
        for name in files:
            if name.endswith(".strings") and name not in ("Localizable.strings", "InfoPlist.strings"):
                (path / name).unlink()
                removed += 1
    print("moved English IB resources:", moved, "removed stale IB strings:", removed)


def append_translations():
    path = ROOT / "Shared" / "zh-Hans.lproj" / "Localizable.strings"
    text = path.read_text(encoding="utf-8")
    added = 0
    lines = []
    for key, value in EXTRA_TRANSLATIONS.items():
        def esc(v):
            return v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        needle = '"{}" = '.format(esc(key))
        if needle in text:
            continue
        lines.append('"{}" = "{}";'.format(esc(key), esc(value)))
        added += 1
    if lines:
        text = text.rstrip("\n") + "\n\n/* News feed and alert strings */\n" + "\n".join(lines) + "\n"
        path.write_text(text, encoding="utf-8")
    print("appended Localizable entries:", added)


def install_language_support():
    dest = ROOT / "AltStore" / "Localization" / "AppLanguage.swift"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "AppLanguage.swift", dest)
    print("installed", dest.relative_to(ROOT))


def patch_file(path, replacements):
    text = path.read_text(encoding="utf-8")
    original = text
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new, 1)
    if text != original:
        path.write_text(text, encoding="utf-8")
        print("patched", path.relative_to(ROOT))


def patch_code():
    news = [
        ("cell.titleLabel.text = newsItem.title", 'cell.titleLabel.text = NSLocalizedString(newsItem.title, comment: "")'),
        ("cell.captionLabel.text = newsItem.caption", 'cell.captionLabel.text = NSLocalizedString(newsItem.caption, comment: "")'),
    ]
    patch_file(ROOT / "AltStore" / "News" / "NewsViewController.swift", news)
    patch_file(ROOT / "AltStore" / "Sources" / "SourceDetailContentViewController.swift", news)
    patch_file(ROOT / "AltStore" / "Settings" / "SettingsViewController.swift", [
        ('UIAlertController(title: "Send Feedback", message: "Choose a method to send feedback:", preferredStyle: .actionSheet)',
         'UIAlertController(title: NSLocalizedString("Send Feedback", comment: ""), message: NSLocalizedString("Choose a method to send feedback:", comment: ""), preferredStyle: .actionSheet)'),
        ('UIAlertAction(title: "Send Email", style: .default)',
         'UIAlertAction(title: NSLocalizedString("Send Email", comment: ""), style: .default)'),
        ('UIAlertAction(title: "Cancel", style: .cancel, handler: nil)',
         'UIAlertAction(title: NSLocalizedString("Cancel", comment: ""), style: .cancel, handler: nil)'),
    ])
    patch_file(ROOT / "AltStore" / "Settings" / "SettingsViewController.swift", [
        (
            "    private enum CreditsRow: Int, CaseIterable\n",
            "    private enum DisplayRow: Int, CaseIterable\n    {\n        case changeAppIcon\n        case language\n    }\n\n    private enum CreditsRow: Int, CaseIterable\n",
        ),
        (
            "        // case .account, .patreon, .display, .instructions, .macDirtyCow: break\n        case .patreon, .display, .instructions, .betaTesting: break\n",
            "        // case .account, .patreon, .display, .instructions, .macDirtyCow: break\n        case .display:\n            let row = DisplayRow.allCases[indexPath.row]\n            switch row\n            {\n            case .changeAppIcon: break\n            case .language: self.showLanguagePicker(sourceView: tableView, sourceRect: tableView.rectForRow(at: indexPath))\n            }\n\n        case .patreon, .instructions, .betaTesting: break\n",
        ),
        (
            "#if !os(tvOS)\nextension SettingsViewController: MFMailComposeViewControllerDelegate\n",
            """extension SettingsViewController
{
    private func showLanguagePicker(sourceView: UIView, sourceRect: CGRect)
    {
        let currentLanguage = AppLanguage.current

        let alertController = UIAlertController(title: NSLocalizedString("Language", comment: ""), message: nil, preferredStyle: .actionSheet)
        for language in AppLanguage.allCases
        {
            let checkmark = (language == currentLanguage) ? "✓ " : ""
            let action = UIAlertAction(title: checkmark + language.displayName, style: .default) { [weak self] _ in
                guard language != AppLanguage.current else { return }
                language.apply()
                self?.showLanguageRestartAlert()
            }
            alertController.addAction(action)
        }

        alertController.addAction(UIAlertAction(title: NSLocalizedString("Cancel", comment: ""), style: .cancel, handler: nil))

        if let popoverPresentationController = alertController.popoverPresentationController
        {
            popoverPresentationController.sourceView = sourceView
            popoverPresentationController.sourceRect = sourceRect
        }

        self.present(alertController, animated: true, completion: nil)
    }

    private func showLanguageRestartAlert()
    {
        let alertController = UIAlertController(
            title: NSLocalizedString("Restart Required", comment: ""),
            message: NSLocalizedString("SideStore needs to restart to apply the new language.", comment: ""),
            preferredStyle: .alert
        )
        alertController.addAction(UIAlertAction(title: NSLocalizedString("Later", comment: ""), style: .cancel, handler: nil))
        alertController.addAction(UIAlertAction(title: NSLocalizedString("Restart Now", comment: ""), style: .default) { _ in
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
                exit(0)
            }
        })
        self.present(alertController, animated: true, completion: nil)
    }
}

#if !os(tvOS)
extension SettingsViewController: MFMailComposeViewControllerDelegate
""",
        ),
    ])
    patch_file(ROOT / "AltStore" / "TabBarController.swift", [
        ('UIAlertController(title: "Sidebar tab group disabled",',
         'UIAlertController(title: NSLocalizedString("Sidebar tab group disabled", comment: ""),'),
        ('UIAlertAction(title: "OK", style: .cancel)',
         'UIAlertAction(title: NSLocalizedString("OK", comment: ""), style: .cancel)'),
    ])


if __name__ == "__main__":
    localize_base_ib()
    append_translations()
    install_language_support()
    patch_code()
    print("finalize done")
