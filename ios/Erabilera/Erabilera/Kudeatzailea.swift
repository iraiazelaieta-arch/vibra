// Mugak eta fokua iOS-en DeviceActivity sistemarekin programatzen ditu.
import DeviceActivity
import FamilyControls
import Foundation
import ManagedSettings

enum Kudeatzailea {
    private static let zentroa = DeviceActivityCenter()

    // MARK: Eguneko muga

    static func mugaAplikatu() throws {
        zentroa.stopMonitoring([.egunekoMuga])

        let hautaketa = Biltegia.mugaHautaketa
        let minutuak = Biltegia.mugaMinutuak
        guard Biltegia.mugaAktibo, !hautaketa.hutsik else {
            ManagedSettingsStore(named: .muga).clearAllSettings()
            return
        }

        let egutegia = DeviceActivitySchedule(
            intervalStart: DateComponents(hour: 0, minute: 0),
            intervalEnd: DateComponents(hour: 23, minute: 59),
            repeats: true
        )

        var gertaerak: [DeviceActivityEvent.Name: DeviceActivityEvent] = [
            .muga: gertaera(hautaketa, minutuak: minutuak)
        ]
        if minutuak > 10 {
            gertaerak[.abisua] = gertaera(hautaketa, minutuak: minutuak - 5)
        }

        try zentroa.startMonitoring(.egunekoMuga, during: egutegia, events: gertaerak)
    }

    /// Gaurko blokeoa kendu (bihar berriro aplikatuko da).
    static func gaurkozDesblokeatu() {
        ManagedSettingsStore(named: .muga).clearAllSettings()
    }

    private static func gertaera(_ h: FamilyActivitySelection, minutuak: Int) -> DeviceActivityEvent {
        DeviceActivityEvent(
            applications: h.applicationTokens,
            categories: h.categoryTokens,
            webDomains: h.webDomainTokens,
            threshold: DateComponents(minute: minutuak)
        )
    }

    // MARK: Fokua

    @discardableResult
    static func fokuaHasi(minutuak: Int) throws -> Date {
        let orain = Date()
        let amaiera = orain.addingTimeInterval(TimeInterval(minutuak * 60))
        let egutegia = Calendar.current

        zentroa.stopMonitoring([.fokua])
        try zentroa.startMonitoring(
            .fokua,
            during: DeviceActivitySchedule(
                intervalStart: egutegia.dateComponents([.hour, .minute, .second], from: orain),
                intervalEnd: egutegia.dateComponents([.hour, .minute, .second], from: amaiera),
                repeats: false
            )
        )

        ManagedSettingsStore(named: .fokua).blokeatu(Biltegia.fokuaHautaketa)
        Biltegia.fokuaHasiera = orain
        Biltegia.fokuaAmaiera = amaiera
        return amaiera
    }

    static func fokuaAmaitu() {
        zentroa.stopMonitoring([.fokua])
        ManagedSettingsStore(named: .fokua).clearAllSettings()
        Biltegia.fokuaAmaiera = nil
    }

    /// Luzapenak fokua garaiz amaitu ez badu, app-a irekitzean garbitu.
    static func fokuaGarbituIraungiBada() {
        if let amaiera = Biltegia.fokuaAmaiera, amaiera <= Date() {
            fokuaAmaitu()
        }
    }
}
