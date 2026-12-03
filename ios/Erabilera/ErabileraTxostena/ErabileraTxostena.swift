// iOS-ek erabilera-datuak luzapen honi bakarrik ematen dizkio, eta luzapenak
// marrazten du ikuspegia app nagusiaren barruan. Datuak ez dira gailutik ateratzen.
import DeviceActivity
import FamilyControls
import ManagedSettings
import SwiftUI

@main
struct ErabileraTxostena: DeviceActivityReportExtension {
    var body: some DeviceActivityReportScene {
        GaurTxostena { GaurIkuspegia(laburpena: $0) }
        AsteaTxostena { AsteaIkuspegia(laburpena: $0) }
    }
}

struct GaurTxostena: DeviceActivityReportScene {
    let context: DeviceActivityReport.Context = .gaur
    let content: (Laburpena) -> GaurIkuspegia

    func makeConfiguration(representing data: DeviceActivityResults<DeviceActivityData>) async -> Laburpena {
        await Laburpena.bildu(data)
    }
}

struct AsteaTxostena: DeviceActivityReportScene {
    let context: DeviceActivityReport.Context = .astea
    let content: (Laburpena) -> AsteaIkuspegia

    func makeConfiguration(representing data: DeviceActivityResults<DeviceActivityData>) async -> Laburpena {
        await Laburpena.bildu(data)
    }
}

// MARK: - Datuak

struct AplikazioErabilera: Identifiable {
    let id: String
    let izena: String
    let tokena: ApplicationToken?
    var iraupena: TimeInterval = 0
    var jasotzeak = 0
    var jakinarazpenak = 0
}

struct KategoriaErabilera: Identifiable {
    var id: String { izena }
    let izena: String
    var iraupena: TimeInterval = 0
}

struct Barra: Identifiable {
    var id: Date { hasiera }
    let hasiera: Date
    let iraupena: TimeInterval
}

struct Laburpena {
    var guztira: TimeInterval = 0
    var barrak: [Barra] = []
    var jasotzeak = 0
    var jakinarazpenak = 0
    var lehenJasotzea: Date?
    var aplikazioak: [AplikazioErabilera] = []
    var kategoriak: [KategoriaErabilera] = []

    static func bildu(_ datuak: DeviceActivityResults<DeviceActivityData>) async -> Laburpena {
        var l = Laburpena()
        var barrak: [Date: TimeInterval] = [:]
        var aplikazioak: [String: AplikazioErabilera] = [:]
        var kategoriak: [String: KategoriaErabilera] = [:]

        for await d in datuak {
            for await segmentua in d.activitySegments {
                l.guztira += segmentua.totalActivityDuration
                barrak[segmentua.dateInterval.start, default: 0] += segmentua.totalActivityDuration
                l.jasotzeak += segmentua.totalPickupsWithoutApplicationActivity
                if let lehena = segmentua.firstPickup {
                    l.lehenJasotzea = min(l.lehenJasotzea ?? lehena, lehena)
                }

                for await kat in segmentua.categories {
                    let kIzena = kat.category.localizedDisplayName ?? "Bestelakoak"
                    kategoriak[kIzena, default: KategoriaErabilera(izena: kIzena)].iraupena += kat.totalActivityDuration

                    for await app in kat.applications {
                        let izena = app.application.localizedDisplayName ?? app.application.bundleIdentifier ?? "Ezezaguna"
                        let gakoa = app.application.bundleIdentifier ?? izena
                        var a = aplikazioak[gakoa] ?? AplikazioErabilera(id: gakoa, izena: izena, tokena: app.application.token)
                        a.iraupena += app.totalActivityDuration
                        a.jasotzeak += app.numberOfPickups
                        a.jakinarazpenak += app.numberOfNotifications
                        aplikazioak[gakoa] = a
                        l.jasotzeak += app.numberOfPickups
                        l.jakinarazpenak += app.numberOfNotifications
                    }
                }
            }
        }

        l.barrak = barrak.map { Barra(hasiera: $0.key, iraupena: $0.value) }.sorted { $0.hasiera < $1.hasiera }
        l.aplikazioak = aplikazioak.values.filter { $0.iraupena > 0 || $0.jasotzeak > 0 }.sorted { $0.iraupena > $1.iraupena }
        l.kategoriak = kategoriak.values.filter { $0.iraupena > 0 }.sorted { $0.iraupena > $1.iraupena }
        return l
    }
}
