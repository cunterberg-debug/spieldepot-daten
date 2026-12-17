import SwiftUI
import Charts

struct DepotDetailView: View {
    let depot: Depot
    @Environment(DepotStore.self) private var store

    private var trades: [Trade] {
        (store.daten?.trades ?? []).filter { $0.depot == depot.key }
    }

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: 4) {
                    Text(Format.euro(depot.wert))
                        .font(.largeTitle.bold().monospacedDigit())
                    Text("\(Format.prozent(depot.renditeProzent)) seit Start")
                        .font(.headline.monospacedDigit())
                        .foregroundStyle(Format.farbe(fuerRendite: depot.renditeProzent))
                    if let stand = depot.stand {
                        Text("Stand \(Tag.lang(stand)) · Bargeld \(Format.euro(depot.bargeld))")
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                    }
                }
                .padding(.vertical, 4)

                Chart(depot.verlauf) { punkt in
                    AreaMark(x: .value("Datum", punkt.tag),
                             yStart: .value("Start", store.daten?.startkapitalEur ?? 10_000),
                             yEnd: .value("Wert", punkt.wert))
                        .foregroundStyle(Farben.fuer(depot.farbe).opacity(0.2))
                        .interpolationMethod(.monotone)
                    LineMark(x: .value("Datum", punkt.tag),
                             y: .value("Wert", punkt.wert))
                        .foregroundStyle(Farben.fuer(depot.farbe))
                        .interpolationMethod(.monotone)
                }
                .chartYScale(domain: .automatic(includesZero: false))
                .frame(height: 180)
            }

            Section("Positionen (\(depot.positionen.count))") {
                if depot.positionen.isEmpty {
                    Text("Nur Bargeld – keine offenen Positionen.")
                        .foregroundStyle(.secondary)
                }
                ForEach(depot.positionen) { p in
                    PositionZeile(position: p, stand: depot.stand)
                }
            }

            if !trades.isEmpty {
                Section("Käufe und Verkäufe") {
                    ForEach(trades) { t in
                        TradeZeile(trade: t, zeigeDepot: false)
                    }
                }
            }
        }
        .navigationTitle(depot.name)
        .navigationBarTitleDisplayMode(.inline)
    }
}

struct PositionZeile: View {
    let position: Position
    let stand: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(position.name).font(.headline)
                Text(position.ticker).font(.caption).foregroundStyle(.secondary)
                Spacer()
                Text(Format.euro(position.wertEur)).font(.headline.monospacedDigit())
            }
            HStack {
                Text("\(Format.zahl(position.stueck, stellen: 4)) Stk. · Einstand \(Format.euro(position.einstandEur)) · Kurs \(Format.euro(position.kursEur))")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Text(Format.prozent(position.gewinnProzent))
                    .font(.subheadline.monospacedDigit())
                    .foregroundStyle(Format.farbe(fuerRendite: position.gewinnProzent))
            }
            if let stand, position.kursdatum < stand {
                Label("Kurs vom \(Tag.kurz(position.kursdatum))", systemImage: "clock.badge.exclamationmark")
                    .font(.caption)
                    .foregroundStyle(.yellow)
            }
        }
        .padding(.vertical, 2)
    }
}
