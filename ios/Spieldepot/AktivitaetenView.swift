import SwiftUI

struct AktivitaetenView: View {
    @Environment(DepotStore.self) private var store

    /// Trades nach Datum gruppiert, neueste zuerst.
    private var gruppen: [(datum: String, trades: [Trade])] {
        let alle = store.daten?.trades ?? []
        let tage = Array(Set(alle.map(\.datum))).sorted(by: >)
        return tage.map { tag in (tag, alle.filter { $0.datum == tag }) }
    }

    var body: some View {
        NavigationStack {
            List {
                if let offen = store.daten?.auftraege, !offen.isEmpty {
                    Section("Offene Aufträge von Claude") {
                        ForEach(offen) { a in
                            VStack(alignment: .leading, spacing: 4) {
                                HStack {
                                    Text("\(a.seite): \(a.aktie ?? a.ticker)").font(.headline)
                                    Spacer()
                                    if let b = a.betragEur {
                                        Text(Format.euro(b)).monospacedDigit()
                                    } else if let s = a.stueck {
                                        Text("\(s) Stk.")
                                    }
                                }
                                Text("Erteilt \(Tag.kurz(a.ausgabedatum)), Ausführung zum nächsten Schlusskurs")
                                    .font(.caption).foregroundStyle(.secondary)
                                if let these = a.these {
                                    Text(these).font(.subheadline)
                                }
                            }
                        }
                    }
                }
                ForEach(gruppen, id: \.datum) { gruppe in
                    Section(Tag.lang(gruppe.datum)) {
                        ForEach(gruppe.trades) { t in
                            TradeZeile(trade: t, zeigeDepot: true)
                        }
                    }
                }
                if gruppen.isEmpty {
                    Text("Noch keine Käufe oder Verkäufe.").foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Aktivitäten")
            .refreshable { await store.aktualisieren() }
        }
    }
}

struct TradeZeile: View {
    let trade: Trade
    let zeigeDepot: Bool
    @Environment(DepotStore.self) private var store

    private var depot: Depot? {
        store.daten?.depots.first { $0.key == trade.depot }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Image(systemName: trade.seite == "Kauf" ? "arrow.down.circle.fill" : "arrow.up.circle.fill")
                    .foregroundStyle(trade.seite == "Kauf" ? Color.green : Color.orange)
                Text("\(trade.seite) \(trade.name)").font(.headline)
                Spacer()
                Text(Format.euro(trade.betragEur)).font(.headline.monospacedDigit())
            }
            HStack(spacing: 6) {
                if zeigeDepot, let depot {
                    Circle().fill(Farben.fuer(depot.farbe)).frame(width: 8, height: 8)
                    Text(depot.name)
                    Text("·")
                }
                Text("\(Format.zahl(trade.stueck, stellen: 4)) Stk. zu \(Format.euro(trade.kursEur))")
            }
            .font(.caption)
            .foregroundStyle(.secondary)
            if !trade.grund.isEmpty {
                Text(trade.grund).font(.subheadline)
            }
        }
        .padding(.vertical, 2)
    }
}
