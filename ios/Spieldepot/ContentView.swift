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
                SignaleView()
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
