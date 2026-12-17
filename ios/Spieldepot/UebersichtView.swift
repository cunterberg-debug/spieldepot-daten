import SwiftUI
import Charts

struct UebersichtView: View {
    @Environment(DepotStore.self) private var store

    var body: some View {
        NavigationStack {
            List {
                if let daten = store.daten {
                    Section {
                        VerlaufChart(depots: daten.depots, startkapital: daten.startkapitalEur)
                            .padding(.vertical, 8)
                    } header: {
                        Text("Start: je \(Format.euro(daten.startkapitalEur)) am \(Tag.kurz(daten.start))")
                    }

                    Section {
                        ForEach(daten.depots) { depot in
                            NavigationLink(value: depot.key) {
                                DepotZeile(depot: depot)
                            }
                        }
                    } footer: {
                        StatusText(daten: daten, fehler: store.fehler)
                    }

                    if !daten.indizes.isEmpty {
                        Section("Zum Vergleich seit Start") {
                            ForEach(daten.indizes) { index in
                                IndexZeile(index: index)
                            }
                        }
                    }

                    if !daten.nachrichten.items.isEmpty {
                        Section {
                            ForEach(Array(daten.nachrichten.items.enumerated()), id: \.offset) { _, n in
                                NachrichtZeile(nachricht: n)
                            }
                        } header: {
                            Text("Börsenlage")
                        } footer: {
                            if let d = daten.nachrichten.datum {
                                Text("Stand \(Tag.lang(d))")
                            }
                        }
                    }
                } else if store.laedt {
                    HStack { Spacer(); ProgressView("Lade Depots …"); Spacer() }
                } else {
                    ContentUnavailableView("Noch keine Daten",
                                           systemImage: "icloud.slash",
                                           description: Text(store.fehler ?? "Zum Laden nach unten ziehen."))
                }
            }
            .navigationTitle("Spieldepots")
            .navigationDestination(for: String.self) { key in
                if let depot = store.daten?.depots.first(where: { $0.key == key }) {
                    DepotDetailView(depot: depot)
                }
            }
            .refreshable { await store.aktualisieren() }
        }
    }
}

// MARK: - Bausteine

struct VerlaufChart: View {
    let depots: [Depot]
    let startkapital: Double

    var body: some View {
        Chart {
            RuleMark(y: .value("Start", startkapital))
                .foregroundStyle(Color.gray.opacity(0.5))
                .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 4]))
            ForEach(depots) { depot in
                ForEach(depot.verlauf) { punkt in
                    LineMark(x: .value("Datum", punkt.tag),
                             y: .value("Wert", punkt.wert))
                        .foregroundStyle(by: .value("Depot", depot.name))
                        .interpolationMethod(.monotone)
                }
            }
        }
        .chartForegroundStyleScale(domain: depots.map(\.name),
                                   range: depots.map { Farben.fuer($0.farbe) })
        .chartYScale(domain: .automatic(includesZero: false))
        .chartLegend(position: .bottom, alignment: .center)
        .frame(height: 220)
    }
}

struct DepotZeile: View {
    let depot: Depot

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            Text("\(depot.rang).")
                .font(.title2.bold())
                .foregroundStyle(.secondary)
                .frame(width: 32, alignment: .leading)
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Circle().fill(Farben.fuer(depot.farbe)).frame(width: 10, height: 10)
                    Text(depot.name).font(.headline)
                }
                Text(depot.beschreibung)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
            }
            Spacer(minLength: 8)
            VStack(alignment: .trailing, spacing: 2) {
                Text(Format.euro(depot.wert))
                    .font(.headline.monospacedDigit())
                Text(Format.prozent(depot.renditeProzent))
                    .font(.subheadline.monospacedDigit())
                    .foregroundStyle(Format.farbe(fuerRendite: depot.renditeProzent))
            }
        }
        .padding(.vertical, 4)
    }
}

struct StatusText: View {
    let daten: DepotDaten
    let fehler: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if let stand = daten.stand {
                Text("Daten vom \(Tag.lang(stand)). Zum Aktualisieren nach unten ziehen.")
            }
            if let fehler {
                Label(fehler, systemImage: "wifi.exclamationmark")
                    .foregroundStyle(.orange)
            }
            if daten.lauf.status != "ok" {
                ForEach(daten.lauf.hinweise, id: \.self) { h in
                    Label(h, systemImage: "exclamationmark.triangle")
                        .foregroundStyle(.yellow)
                }
            }
        }
        .padding(.top, 4)
    }
}

struct IndexZeile: View {
    let index: BoersenIndex

    var body: some View {
        HStack {
            Text(index.name)
            Spacer()
            if let letzter = index.verlauf.last {
                Text(Format.zahl(letzter.wert, stellen: 0))
                    .monospacedDigit()
                    .foregroundStyle(.secondary)
            }
            if let p = index.veraenderungProzent {
                Text(Format.prozent(p))
                    .monospacedDigit()
                    .foregroundStyle(Format.farbe(fuerRendite: p))
                    .frame(minWidth: 70, alignment: .trailing)
            }
        }
    }
}

struct NachrichtZeile: View {
    let nachricht: Nachricht
    @State private var offen = false

    var body: some View {
        DisclosureGroup(isExpanded: $offen) {
            VStack(alignment: .leading, spacing: 8) {
                Text(nachricht.text)
                Text(nachricht.auswirkung)
                    .foregroundStyle(.secondary)
            }
            .font(.subheadline)
            .padding(.vertical, 4)
        } label: {
            Label {
                Text(nachricht.titel).font(.headline)
            } icon: {
                Image(systemName: nachricht.symbol)
                    .foregroundStyle(.blue)
            }
        }
    }
}
