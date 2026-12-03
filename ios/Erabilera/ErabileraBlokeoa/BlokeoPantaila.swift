// Blokeatutako aplikazio bat irekitzean iOS-ek erakusten duen pantaila, euskaraz.
import ManagedSettings
import ManagedSettingsUI
import UIKit

class BlokeoPantaila: ShieldConfigurationDataSource {
    private func konfigurazioa(_ izena: String?) -> ShieldConfiguration {
        let fokua = Biltegia.fokuaAktibo
        let zer = izena.map { "«\($0)»" } ?? "Aplikazio hau"

        let izenburua: String
        let azpititulua: String
        let ikonoa: String
        if fokua {
            izenburua = "Fokuan zaude"
            ikonoa = "target"
            if let amaiera = Biltegia.fokuaAmaiera {
                azpititulua = "\(zer) blokeatuta dago \(Formatua.ordua(amaiera)) arte. Jarraitu horrela!"
            } else {
                azpititulua = "\(zer) blokeatuta dago fokua amaitu arte."
            }
        } else {
            izenburua = "Gaurko muga beteta"
            ikonoa = "hourglass"
            azpititulua = "\(zer) aplikazioarekin gaurko denbora agortu duzu. Bihar berriro!"
        }

        return ShieldConfiguration(
            backgroundBlurStyle: .systemThickMaterial,
            backgroundColor: UIColor.systemIndigo.withAlphaComponent(0.15),
            icon: UIImage(systemName: ikonoa),
            title: ShieldConfiguration.Label(text: izenburua, color: .label),
            subtitle: ShieldConfiguration.Label(text: azpititulua, color: .secondaryLabel),
            primaryButtonLabel: ShieldConfiguration.Label(text: "Ados", color: .white),
            primaryButtonBackgroundColor: .systemIndigo,
            secondaryButtonLabel: nil
        )
    }

    override func configuration(shielding application: Application) -> ShieldConfiguration {
        konfigurazioa(application.localizedDisplayName)
    }

    override func configuration(shielding application: Application, in category: ActivityCategory) -> ShieldConfiguration {
        konfigurazioa(application.localizedDisplayName)
    }

    override func configuration(shielding webDomain: WebDomain) -> ShieldConfiguration {
        konfigurazioa(webDomain.domain)
    }

    override func configuration(shielding webDomain: WebDomain, in category: ActivityCategory) -> ShieldConfiguration {
        konfigurazioa(webDomain.domain)
    }
}
