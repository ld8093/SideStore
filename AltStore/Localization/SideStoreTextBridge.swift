import Foundation
import SwiftUI

// Replacement for SwiftUI's Text.init<S: StringProtocol>(_:).
// SwiftUI treats a String argument as verbatim text. Look the exact string up
// in the app's Localizable.strings first, then fall back to the original text.
@_silgen_name("STSwiftUITextStringProtocol")
public func stTextStringProtocol<S: StringProtocol>(_ content: __owned S) -> Text {
    let original = String(content)
    let translated = Bundle.main.localizedString(forKey: original, value: nil, table: nil)
    if translated != original && !translated.isEmpty {
        return Text(verbatim: translated)
    }
    return Text(verbatim: original)
}
