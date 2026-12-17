import Foundation
import Observation

/// Lädt app/depot.json aus dem öffentlichen GitHub-Repository – ohne Schlüssel.
/// Die letzte erfolgreiche Antwort wird lokal gespeichert, damit die App auch offline etwas zeigt.
@MainActor
@Observable
final class DepotStore {
    var daten: DepotDaten?
    var fehler: String?
    var laedt = false
    var geladenAm: Date?

    static let quelle = URL(string: "https://raw.githubusercontent.com/cunterberg-debug/spieldepot-daten/main/app/depot.json")!

    private var cacheURL: URL {
        URL.documentsDirectory.appending(path: "depot.json")
    }

    init() {
        if let data = try? Data(contentsOf: cacheURL) {
            daten = try? Self.dekodieren(data)
        }
    }

    func aktualisieren() async {
        guard !laedt else { return }
        laedt = true
        defer { laedt = false }

        // Zeitstempel anhängen, damit kein zwischengespeicherter alter Stand kommt.
        var teile = URLComponents(url: Self.quelle, resolvingAgainstBaseURL: false)!
        teile.queryItems = [URLQueryItem(name: "t", value: String(Int(Date().timeIntervalSince1970)))]
        var anfrage = URLRequest(url: teile.url!)
        anfrage.cachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        anfrage.timeoutInterval = 20

        do {
            let (data, antwort) = try await URLSession.shared.data(for: anfrage)
            if let http = antwort as? HTTPURLResponse, http.statusCode != 200 {
                fehler = "Laden fehlgeschlagen (Fehler \(http.statusCode))."
                return
            }
            let neu = try Self.dekodieren(data)
            daten = neu
            try? data.write(to: cacheURL, options: .atomic)
            fehler = nil
            geladenAm = Date()
        } catch let e as DecodingError {
            fehler = "Die Daten haben ein unerwartetes Format: \(Self.beschreibe(e))"
        } catch {
            fehler = "Keine Verbindung – es wird der letzte gespeicherte Stand gezeigt."
        }
    }

    /// Lädt neu, wenn der letzte Abruf länger als fünf Minuten her ist.
    func aktualisierenWennAlt() async {
        if let geladenAm, Date().timeIntervalSince(geladenAm) < 300 { return }
        await aktualisieren()
    }

    static func dekodieren(_ data: Data) throws -> DepotDaten {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(DepotDaten.self, from: data)
    }

    private static func beschreibe(_ e: DecodingError) -> String {
        switch e {
        case .keyNotFound(let key, _): return "Feld \(key.stringValue) fehlt"
        case .typeMismatch(_, let ctx), .valueNotFound(_, let ctx), .dataCorrupted(let ctx):
            return ctx.codingPath.map(\.stringValue).joined(separator: ".")
        @unknown default: return "unbekannt"
        }
    }
}
