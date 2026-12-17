import SwiftUI

struct ContentView: View {
    @State private var store = DepotStore()
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        TabView {
            Tab("Depots", systemImage: "chart.pie.fill") {
                UebersichtView()
            }
            Tab("Signale", systemImage: "light.beacon.max.fill") {
                NavigationStack {
                    ContentUnavailableView("Kommt in Etappe 2",
                                           systemImage: "chart.xyaxis.line",
                                           description: Text("Hier erscheinen die Chartsignale mit Kursverlauf und Stochastik."))
                        .navigationTitle("Signale")
                }
            }
            Tab("Aktivitäten", systemImage: "list.bullet.rectangle.fill") {
                AktivitaetenView()
            }
            Tab("Journal", systemImage: "book.fill") {
                JournalView()
            }
        }
        .environment(store)
        .preferredColorScheme(.dark)
        .task { await store.aktualisieren() }
        .onChange(of: scenePhase) { _, neu in
            if neu == .active {
                Task { await store.aktualisierenWennAlt() }
            }
        }
    }
}
