import DeviceActivity
import SwiftUI

struct ErabileraIkuspegia: View {
    enum Tartea: String, CaseIterable, Identifiable {
        case gaur = "Gaur"
        case astea = "Azken 7 egunak"
        var id: Self { self }
    }

    @State private var tartea: Tartea = .gaur
    @State private var gaurIragazkia = Iragazkiak.gaur()
    @State private var asteaIragazkia = Iragazkiak.astea()
    @Environment(\.scenePhase) private var fasea

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("Tartea", selection: $tartea) {
                    ForEach(Tartea.allCases) { Text($0.rawValue).tag($0) }
                }
                .pickerStyle(.segmented)
                .padding(.horizontal)
                .padding(.bottom, 8)

                switch tartea {
                case .gaur:
                    DeviceActivityReport(.gaur, filter: gaurIragazkia)
                case .astea:
                    DeviceActivityReport(.astea, filter: asteaIragazkia)
                }
            }
            .frame(maxHeight: .infinity, alignment: .top)
            .navigationTitle("Erabilera")
        }
        .onChange(of: fasea) { _, berria in
            // Egun berria bada, iragazkiak eguneratu.
            if berria == .active {
                gaurIragazkia = Iragazkiak.gaur()
                asteaIragazkia = Iragazkiak.astea()
            }
        }
    }
}
