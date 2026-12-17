import Foundation
import SwiftUI

enum Format {
    static let de = Locale(identifier: "de_DE")

    static func euro(_ x: Double) -> String {
        x.formatted(.currency(code: "EUR").locale(de))
    }

    /// Preis in Handelswährung, z. B. "327,64 $" oder "834,30 €"
    static func preis(_ x: Double, waehrung: String) -> String {
        x.formatted(.currency(code: waehrung).locale(de))
    }

    static func prozent(_ p: Double) -> String {
        (p / 100).formatted(.percent.precision(.fractionLength(1)).sign(strategy: .always(includingZero: false)).locale(de))
    }

    static func zahl(_ x: Double, stellen: Int = 2) -> String {
        x.formatted(.number.precision(.fractionLength(0...stellen)).locale(de))
    }

    static func farbe(fuerRendite p: Double) -> Color {
        if p > 0.05 { return .green }
        if p < -0.05 { return .red }
        return .secondary
    }
}

enum Tag {
    /// "2026-12-16" -> Datum (12 Uhr UTC, damit kein Zeitzonen-Versatz entsteht)
    static func datum(_ s: String) -> Date {
        (try? Date(String(s.prefix(10)) + "T12:00:00Z", strategy: .iso8601)) ?? .distantPast
    }

    /// "Mittwoch, 16. Dezember"
    static func lang(_ s: String) -> String {
        datum(s).formatted(.dateTime.weekday(.wide).day().month(.wide).locale(Format.de))
    }

    /// "16.12.2026"
    static func kurz(_ s: String) -> String {
        datum(s).formatted(.dateTime.day(.twoDigits).month(.twoDigits).year().locale(Format.de))
    }
}

enum Farben {
    static func fuer(_ name: String) -> Color {
        switch name {
        case "gelb": return .yellow
        case "gruen": return .green
        case "blau": return .blue
        case "rot": return .red
        default: return .gray
        }
    }
}
