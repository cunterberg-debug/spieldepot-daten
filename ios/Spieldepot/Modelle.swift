import Foundation

// Abbild von app/depot.json (Format 2). Feldnamen werden aus snake_case übersetzt.

struct DepotDaten: Decodable {
    let version: Int
    let erstellt: String
    let stand: String?
    let start: String
    let startkapitalEur: Double
    let lauf: Lauf
    let depots: [Depot]
    let signale: [Signal]
    let indizes: [BoersenIndex]
    let trades: [Trade]
    let auftraege: [Auftrag]
    let journal: [JournalEintrag]
    let nachrichten: Nachrichten
}

struct Lauf: Decodable {
    let status: String
    let hinweise: [String]
    let letzterLauf: String?
}

struct Depot: Decodable, Identifiable {
    let key: String
    let name: String
    let beschreibung: String
    let farbe: String
    let stand: String?
    let wert: Double
    let bargeld: Double
    let renditeProzent: Double
    let verlauf: [WertPunkt]
    let positionen: [Position]
    let rang: Int
    var id: String { key }
}

struct WertPunkt: Decodable, Identifiable {
    let datum: String
    let wert: Double
    var id: String { datum }
    var tag: Date { Tag.datum(datum) }
}

struct Position: Decodable, Identifiable {
    let ticker: String
    let name: String
    let waehrung: String
    let stueck: Double
    let einstandEur: Double
    let kursEur: Double
    let kursdatum: String
    let wertEur: Double
    let gewinnProzent: Double
    var id: String { ticker }
}

struct Signal: Decodable, Identifiable {
    let ticker: String
    let name: String
    let waehrung: String
    let beobachtung: Bool
    let imSignaldepot: Bool
    let signalHeute: String?
    let datum: String
    let schluss: Double
    let sma200: Double?
    let sma20: Double?
    let k: Double?
    let d: Double?
    let tief20: Double?
    let lage: String
    let verlauf: [SignalPunkt]
    var id: String { ticker }
}

struct SignalPunkt: Decodable, Identifiable {
    let datum: String
    let schluss: Double
    let sma200: Double?
    let k: Double?
    let d: Double?
    var id: String { datum }
    var tag: Date { Tag.datum(datum) }
}

struct BoersenIndex: Decodable, Identifiable {
    let key: String
    let name: String
    let verlauf: [WertPunkt]
    var id: String { key }

    /// Veränderung seit dem ersten Wert in Prozent.
    var veraenderungProzent: Double? {
        guard let erster = verlauf.first?.wert, let letzter = verlauf.last?.wert, erster > 0 else { return nil }
        return (letzter / erster - 1) * 100
    }
}

struct Trade: Decodable, Identifiable {
    let datum: String
    let depot: String
    let ticker: String
    let seite: String
    let stueck: Double
    let kursEur: Double
    let betragEur: Double
    let gebuehrEur: Double
    let grund: String
    let name: String
    var id: String { "\(datum)-\(depot)-\(ticker)-\(seite)" }
}

struct Auftrag: Decodable, Identifiable {
    let id: String
    let ausgabedatum: String
    let ticker: String
    let aktie: String?
    let seite: String
    let status: String
    let these: String?
    let betragEur: Double?
    /// Stückzahl als Text, weil auch "alle" vorkommt.
    let stueck: String?

    enum CodingKeys: String, CodingKey {
        case id, ausgabedatum, ticker, aktie, seite, status, these, betragEur, stueck
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        ausgabedatum = try c.decode(String.self, forKey: .ausgabedatum)
        ticker = try c.decode(String.self, forKey: .ticker)
        aktie = try c.decodeIfPresent(String.self, forKey: .aktie)
        seite = try c.decode(String.self, forKey: .seite)
        status = try c.decode(String.self, forKey: .status)
        these = try c.decodeIfPresent(String.self, forKey: .these)
        betragEur = try c.decodeIfPresent(Double.self, forKey: .betragEur)
        if let zahl = try? c.decodeIfPresent(Double.self, forKey: .stueck) {
            stueck = Format.zahl(zahl, stellen: 4)
        } else {
            stueck = try? c.decodeIfPresent(String.self, forKey: .stueck)
        }
    }
}

struct JournalEintrag: Decodable, Identifiable {
    let datum: String
    let text: String
    var id: String { datum }
}

struct Nachrichten: Decodable {
    let datum: String?
    let items: [Nachricht]
}

struct Nachricht: Decodable {
    let symbol: String
    let titel: String
    let text: String
    let auswirkung: String
}
