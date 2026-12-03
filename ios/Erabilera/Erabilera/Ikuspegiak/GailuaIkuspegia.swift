import SwiftUI
import UIKit

/// Gailuaren egoera: bateria, biltegiratzea, memoria, tenperatura...
struct GailuaIkuspegia: View {
    @State private var egoera = GailuEgoera.orain()

    var body: some View {
        NavigationStack {
            List {
                Section("Bateria") {
                    HStack(spacing: 16) {
                        Image(systemName: egoera.bateriaIkonoa)
                            .font(.system(size: 40))
                            .foregroundStyle(egoera.bateriaKolorea)
                        VStack(alignment: .leading) {
                            Text(egoera.bateriaMaila.map { "\(Int($0 * 100))%" } ?? "—")
                                .font(.system(size: 34, weight: .bold, design: .rounded))
                            Text(egoera.bateriaEgoera).foregroundStyle(.secondary)
                        }
                    }
                    .padding(.vertical, 4)
                    Lerroa("Energia aurrezteko modua", egoera.energiaAurreztea ? "Aktibatuta" : "Desaktibatuta")
                }

                Section("Biltegiratzea") {
                    if let guztira = egoera.biltegiGuztira, let libre = egoera.biltegiLibre, guztira > 0 {
                        let erabilia = guztira - libre
                        VStack(alignment: .leading, spacing: 8) {
                            ProgressView(value: Double(erabilia), total: Double(guztira))
                                .tint(Double(libre) / Double(guztira) < 0.1 ? .red : .indigo)
                            Text("\(bytes(erabilia)) erabilita · \(bytes(libre)) libre")
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                        }
                        .padding(.vertical, 4)
                        Lerroa("Guztira", bytes(guztira))
                    } else {
                        Text("Ezin izan da irakurri").foregroundStyle(.secondary)
                    }
                }

                Section("Sistema") {
                    Lerroa("Modeloa", egoera.modeloa)
                    Lerroa("iOS bertsioa", egoera.iosBertsioa)
                    Lerroa("RAM memoria", bytes(Int64(egoera.memoria)))
                    Lerroa("Prozesadore-nukleoak", "\(egoera.nukleoak)")
                    Lerroa("Tenperatura", egoera.tenperatura)
                    Lerroa("Azken berrabiaraztetik", egoera.piztutaDenbora)
                }
            }
            .navigationTitle("Gailua")
            .refreshable { egoera = .orain() }
            .task {
                while !Task.isCancelled {
                    egoera = .orain()
                    try? await Task.sleep(for: .seconds(5))
                }
            }
        }
    }

    private func bytes(_ b: Int64) -> String {
        ByteCountFormatter.string(fromByteCount: b, countStyle: .file)
    }
}

private struct Lerroa: View {
    let izena: String
    let balioa: String
    init(_ izena: String, _ balioa: String) { self.izena = izena; self.balioa = balioa }

    var body: some View {
        LabeledContent(izena, value: balioa)
    }
}

struct GailuEgoera {
    var bateriaMaila: Float?
    var bateriaEgoera: String
    var bateriaIkonoa: String
    var bateriaKolorea: Color
    var energiaAurreztea: Bool
    var biltegiGuztira: Int64?
    var biltegiLibre: Int64?
    var modeloa: String
    var iosBertsioa: String
    var memoria: UInt64
    var nukleoak: Int
    var tenperatura: String
    var piztutaDenbora: String

    @MainActor
    static func orain() -> GailuEgoera {
        let gailua = UIDevice.current
        gailua.isBatteryMonitoringEnabled = true
        let prozesua = ProcessInfo.processInfo

        let maila: Float? = gailua.batteryLevel >= 0 ? gailua.batteryLevel : nil
        let egoera: String
        switch gailua.batteryState {
        case .charging: egoera = "Kargatzen"
        case .full: egoera = "Beteta"
        case .unplugged: egoera = "Deskonektatuta"
        default: egoera = "Ezezaguna"
        }

        let ikonoa: String
        if gailua.batteryState == .charging || gailua.batteryState == .full {
            ikonoa = "battery.100percent.bolt"
        } else {
            switch maila ?? 0 {
            case 0.75...: ikonoa = "battery.100percent"
            case 0.5..<0.75: ikonoa = "battery.75percent"
            case 0.25..<0.5: ikonoa = "battery.50percent"
            case 0.1..<0.25: ikonoa = "battery.25percent"
            default: ikonoa = "battery.0percent"
            }
        }
        let kolorea: Color = prozesua.isLowPowerModeEnabled ? .yellow : ((maila ?? 1) < 0.2 ? .red : .green)

        let etxea = URL(fileURLWithPath: NSHomeDirectory())
        let balioak = try? etxea.resourceValues(forKeys: [
            .volumeTotalCapacityKey, .volumeAvailableCapacityForImportantUsageKey,
        ])

        let tenperatura: String
        switch prozesua.thermalState {
        case .nominal: tenperatura = "Normala"
        case .fair: tenperatura = "Epela"
        case .serious: tenperatura = "Beroa"
        case .critical: tenperatura = "Oso beroa!"
        @unknown default: tenperatura = "Ezezaguna"
        }

        return GailuEgoera(
            bateriaMaila: maila,
            bateriaEgoera: egoera,
            bateriaIkonoa: ikonoa,
            bateriaKolorea: kolorea,
            energiaAurreztea: prozesua.isLowPowerModeEnabled,
            biltegiGuztira: balioak?.volumeTotalCapacity.map(Int64.init),
            biltegiLibre: balioak?.volumeAvailableCapacityForImportantUsage,
            modeloa: modeloIdentifikatzailea(),
            iosBertsioa: "\(gailua.systemName) \(gailua.systemVersion)",
            memoria: prozesua.physicalMemory,
            nukleoak: prozesua.processorCount,
            tenperatura: tenperatura,
            piztutaDenbora: Formatua.iraupena(prozesua.systemUptime)
        )
    }

    /// Adib. "iPhone16,1"
    private static func modeloIdentifikatzailea() -> String {
        var sistema = utsname()
        uname(&sistema)
        let id = withUnsafeBytes(of: &sistema.machine) { buf in
            String(decoding: buf.prefix(while: { $0 != 0 }), as: UTF8.self)
        }
        return id.isEmpty ? UIDevice.current.model : id
    }
}
