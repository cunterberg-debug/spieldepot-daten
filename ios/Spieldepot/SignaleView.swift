import SwiftUI
import Charts

struct SignaleView: View {
    @Environment(DepotStore.self) private var store

    private var signale: [Signal] { store.daten?.signale ?? [] }

    var body: some View {
        NavigationStack {
            List {
                let heute = signale.filter { $0.signalHeute != nil }
                if !heute.isEmpty {
                    Section("Signal am letzten Handelstag") {
                        ForEach(heute) { s in
                            NavigationLink(value: s.ticker) { SignalZeile(signal: s) }
                        }
                    }
                }
                Section {
                    ForEach(signale.filter { !$0.beobachtung }) { s in
                        NavigationLink(value: s.ticker) { SignalZeile(signal: s) }
                    }
                } header: {
                    Text("Aktien des Signal-Depots")
                } footer: {
                    if let datum = signale.first?.datum {
                        Text("Stand \(Tag.lang(datum)). Kauf: Kurs über 200-Tage-Linie und Stochastik dreht aus unter 20 nach oben. Verkauf: Bruch des 20-Tage-Tiefs oder Stochastik dreht aus über 80 nach unten.")
                    }
                }
                let beobachtet = signale.filter { $0.beobachtung }
                if !beobachtet.isEmpty {
                    Section {
                        ForEach(beobachtet) { s in
                            NavigationLink(value: s.ticker) { SignalZeile(signal: s) }
                        }
                    } header: {
                        Text("Nur beobachtet")
                    } footer: {
                        Text("Wird mitgerechnet, aber nie gekauft oder verkauft.")
                    }
                }
                if signale.isEmpty {
                    Text("Noch keine Signaldaten.").foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Signale")
            .navigationDestination(for: String.self) { ticker in
                if let s = signale.first(where: { $0.ticker == ticker }) {
                    SignalDetailView(signal: s)
                }
            }
            .refreshable { await store.aktualisieren() }
        }
    }
}

struct SignalZeile: View {
    let signal: Signal

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Text(signal.name).font(.headline)
                Text(signal.ticker).font(.caption).foregroundStyle(.secondary)
                if signal.imSignaldepot {
                    Text("im Depot")
                        .font(.caption2.bold())
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(Color.green.opacity(0.25), in: Capsule())
                }
                Spacer()
                Text(Format.preis(signal.schluss, waehrung: signal.waehrung))
                    .font(.subheadline.monospacedDigit())
            }
            HStack(spacing: 6) {
                if let s = signal.signalHeute {
                    Label(s == "Kauf" ? "Kaufsignal" : "Verkaufssignal",
                          systemImage: s == "Kauf" ? "arrow.down.circle.fill" : "arrow.up.circle.fill")
                        .font(.caption.bold())
                        .foregroundStyle(s == "Kauf" ? Color.green : Color.orange)
                }
                Text(signal.lage)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                if let k = signal.k {
                    Text("%K \(Format.zahl(k, stellen: 0))")
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(k < 20 ? Color.green : (k > 80 ? Color.orange : Color.secondary))
                }
            }
        }
        .padding(.vertical, 2)
    }
}

struct SignalDetailView: View {
    let signal: Signal

    private var mitSMA: [SignalPunkt] { signal.verlauf.filter { $0.sma200 != nil } }
    private var mitStochastik: [SignalPunkt] { signal.verlauf.filter { $0.k != nil && $0.d != nil } }

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: 4) {
                    Text(Format.preis(signal.schluss, waehrung: signal.waehrung))
                        .font(.largeTitle.bold().monospacedDigit())
                    Text("Schluss \(Tag.lang(signal.datum))")
                        .font(.subheadline).foregroundStyle(.secondary)
                    Text(signal.lage)
                        .font(.headline)
                        .padding(.top, 4)
                }
                .padding(.vertical, 4)
            }

            Section("Kurs und 200-Tage-Linie") {
                Chart {
                    ForEach(signal.verlauf) { p in
                        LineMark(x: .value("Datum", p.tag), y: .value("Preis", p.schluss))
                            .foregroundStyle(by: .value("Linie", "Kurs"))
                    }
                    ForEach(mitSMA) { p in
                        LineMark(x: .value("Datum", p.tag), y: .value("Preis", p.sma200 ?? 0))
                            .foregroundStyle(by: .value("Linie", "200-Tage-Linie"))
                            .lineStyle(StrokeStyle(lineWidth: 1.5, dash: [5, 3]))
                    }
                }
                .chartForegroundStyleScale(["Kurs": Color.blue, "200-Tage-Linie": Color.orange])
                .chartYScale(domain: .automatic(includesZero: false))
                .chartLegend(position: .bottom)
                .frame(height: 220)
                .padding(.vertical, 6)
            }

            Section {
                Chart {
                    RuleMark(y: .value("Grenze", 80))
                        .foregroundStyle(Color.orange.opacity(0.6))
                        .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 4]))
                    RuleMark(y: .value("Grenze", 20))
                        .foregroundStyle(Color.green.opacity(0.6))
                        .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 4]))
                    ForEach(mitStochastik) { p in
                        LineMark(x: .value("Datum", p.tag), y: .value("Wert", p.k ?? 0))
                            .foregroundStyle(by: .value("Linie", "%K"))
                    }
                    ForEach(mitStochastik) { p in
                        LineMark(x: .value("Datum", p.tag), y: .value("Wert", p.d ?? 0))
                            .foregroundStyle(by: .value("Linie", "%D"))
                    }
                }
                .chartForegroundStyleScale(["%K": Color.purple, "%D": Color.gray])
                .chartYScale(domain: 0...100)
                .chartLegend(position: .bottom)
                .frame(height: 160)
                .padding(.vertical, 6)
            } header: {
                Text("Stochastik (14/3/3)")
            } footer: {
                Text("Unter 20 gilt die Aktie als überverkauft, über 80 als überkauft.")
            }

            Section("Kennzahlen") {
                Kennzahl(name: "Schlusskurs", wert: Format.preis(signal.schluss, waehrung: signal.waehrung))
                Kennzahl(name: "200-Tage-Linie", wert: signal.sma200.map { Format.preis($0, waehrung: signal.waehrung) } ?? "zu wenig Historie")
                Kennzahl(name: "20-Tage-Linie", wert: signal.sma20.map { Format.preis($0, waehrung: signal.waehrung) } ?? "–")
                Kennzahl(name: "20-Tage-Tief (Unterstützung)", wert: signal.tief20.map { Format.preis($0, waehrung: signal.waehrung) } ?? "–")
                Kennzahl(name: "%K / %D", wert: "\(signal.k.map { Format.zahl($0, stellen: 1) } ?? "–") / \(signal.d.map { Format.zahl($0, stellen: 1) } ?? "–")")
                Kennzahl(name: "Im Signal-Depot", wert: signal.beobachtung ? "nur beobachtet" : (signal.imSignaldepot ? "ja" : "nein, Bargeld"))
            }
        }
        .navigationTitle(signal.name)
        .navigationBarTitleDisplayMode(.inline)
    }
}

struct Kennzahl: View {
    let name: String
    let wert: String

    var body: some View {
        HStack {
            Text(name)
            Spacer()
            Text(wert).monospacedDigit().foregroundStyle(.secondary)
        }
    }
}
