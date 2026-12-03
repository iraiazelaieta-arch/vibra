// iOS-ek atzeko planoan esnatzen du luzapen hau: eguna hastean, muga betetzean
// edo fokua amaitzean. Hemen ezartzen eta kentzen dira blokeoak.
import DeviceActivity
import FamilyControls
import Foundation
import ManagedSettings

class MonitoreLuzapena: DeviceActivityMonitor {
    override func intervalDidStart(for activity: DeviceActivityName) {
        super.intervalDidStart(for: activity)
        if activity == .egunekoMuga {
            // Egun berria: atzoko blokeoak kendu.
            ManagedSettingsStore(named: .muga).clearAllSettings()
        }
    }

    override func intervalDidEnd(for activity: DeviceActivityName) {
        super.intervalDidEnd(for: activity)
        if activity == .fokua {
            ManagedSettingsStore(named: .fokua).clearAllSettings()
            Biltegia.fokuaAmaiera = nil
            Jakinarazpena.bidali("Fokua amaitu da 🎉", "Lan bikaina! Aplikazioak berriro erabil ditzakezu.", id: "fokua-amaiera")
        }
    }

    override func eventDidReachThreshold(_ event: DeviceActivityEvent.Name, activity: DeviceActivityName) {
        super.eventDidReachThreshold(event, activity: activity)
        guard activity == .egunekoMuga else { return }

        switch event {
        case .abisua:
            Jakinarazpena.bidali("5 minutu falta dira ⏳", "Gaurko mugara iristear zaude.", id: "muga-abisua")
        case .muga:
            ManagedSettingsStore(named: .muga).blokeatu(Biltegia.mugaHautaketa)
            Jakinarazpena.bidali(
                "Gaurko muga beteta",
                "Aukeratutako aplikazioak blokeatu dira bihar arte.",
                id: "muga-beteta"
            )
        default:
            break
        }
    }
}
