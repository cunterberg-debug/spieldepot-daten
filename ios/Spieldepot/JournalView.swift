import SwiftUI

struct JournalView: View {
    @Environment(DepotStore.self) private var store

    var body: some View {
        NavigationStack {
            List {
                let eintraege = store.daten?.journal ?? []
                if eintraege.isEmpty {
                    Text("Noch keine Einträge.").foregroundStyle(.secondary)
                }
                ForEach(eintraege) { e in
                    Section(Tag.lang(e.datum)) {
                        Text(e.text)
                            .font(.body)
                            .padding(.vertical, 4)
                    }
                }
            }
            .navigationTitle("Claudes Journal")
            .refreshable { await store.aktualisieren() }
        }
    }
}
