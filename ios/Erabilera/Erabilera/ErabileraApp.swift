import FamilyControls
import SwiftUI
import UserNotifications

@main
struct ErabileraApp: App {
    @State private var baimena = Baimena()

    var body: some Scene {
        WindowGroup {
            ErroIkuspegia()
                .environment(baimena)
                .environment(\.locale, Formatua.euskara)
        }
    }
}

@Observable
@MainActor
final class Baimena {
    var egoera: AuthorizationStatus = AuthorizationCenter.shared.authorizationStatus
    var errorea: String?

    func eskatu() async {
        do {
            try await AuthorizationCenter.shared.requestAuthorization(for: .individual)
            errorea = nil
        } catch {
            errorea = "Ezin izan da baimena lortu: \(error.localizedDescription)"
        }
        egoera = AuthorizationCenter.shared.authorizationStatus
        _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge])
    }

    func eguneratu() {
        egoera = AuthorizationCenter.shared.authorizationStatus
    }
}

struct ErroIkuspegia: View {
    @Environment(Baimena.self) private var baimena
    @Environment(\.scenePhase) private var fasea

    var body: some View {
        Group {
            if baimena.egoera == .approved {
                TabView {
                    ErabileraIkuspegia()
                        .tabItem { Label("Erabilera", systemImage: "chart.bar.fill") }
                    MugakIkuspegia()
                        .tabItem { Label("Mugak", systemImage: "hourglass") }
                    FokuaIkuspegia()
                        .tabItem { Label("Fokua", systemImage: "target") }
                    GailuaIkuspegia()
                        .tabItem { Label("Gailua", systemImage: "iphone") }
                }
            } else {
                OngiEtorriIkuspegia()
            }
        }
        .onChange(of: fasea) { _, berria in
            if berria == .active { baimena.eguneratu() }
        }
    }
}
