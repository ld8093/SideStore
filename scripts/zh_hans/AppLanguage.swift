//
//  AppLanguage.swift
//  SideStore
//
//  In-app language selection (Follow System / English / Simplified Chinese / Traditional Chinese).
//

import Foundation
import UIKit

enum AppLanguage: String, CaseIterable
{
    case system
    case english = "en"
    case simplifiedChinese = "zh-Hans"
    case traditionalChinese = "zh-Hant"

    static let defaultsKey = "SideStoreAppLanguage"

    static var current: AppLanguage
    {
        guard let rawValue = UserDefaults.standard.string(forKey: Self.defaultsKey) else {
            return .system
        }
        return AppLanguage(rawValue: rawValue) ?? .system
    }

    /// Display name shown in the language picker. System follows the currently active
    /// localization, while the three concrete languages are always shown in their own script.
    var displayName: String
    {
        switch self
        {
        case .system:
            return NSLocalizedString("Follow System", comment: "")
        case .english:
            return "English"
        case .simplifiedChinese:
            return "简体中文"
        case .traditionalChinese:
            return "繁體中文"
        }
    }

    var appleLanguageCode: String?
    {
        switch self
        {
        case .system: return nil
        case .english, .simplifiedChinese, .traditionalChinese: return rawValue
        }
    }

    /// Stores the selection and writes the matching AppleLanguages override.
    /// The new localization is loaded the next time SideStore launches.
    func apply()
    {
        let defaults = UserDefaults.standard
        if self == .system {
            defaults.removeObject(forKey: Self.defaultsKey)
            defaults.removeObject(forKey: "AppleLanguages")
        } else {
            defaults.set(rawValue, forKey: Self.defaultsKey)
            if let code = appleLanguageCode {
                defaults.set([code], forKey: "AppleLanguages")
            }
        }
        defaults.synchronize()
    }
}
