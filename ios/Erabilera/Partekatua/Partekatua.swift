// App nagusiak eta luzapen guztiek partekatzen duten kodea.
import Foundation
import DeviceActivity
import FamilyControls
import ManagedSettings
import UserNotifications

enum Partekatua {
    /// App Group-a Info.plist-etik irakurtzen da (project.yml-ko APP_GROUP).
    static let appTaldea: String =
        Bundle.main.object(forInfoDictionaryKey: "AppGroup") as? String ?? "group.eus.vibra.erabilera"

    static var lehenespenak: UserDefaults {
        UserDefaults(suiteName: appTaldea) ?? .standard
    }
}

// MARK: - Izenak

extension DeviceActivityName {
    /// Egunero 00:00etatik 23:59ra errepikatzen den jarraipena (eguneko muga).
    static let egunekoMuga = Self("egunekoMuga")
    /// Fokua: behin bakarrik, hasieratik amaierara.
    static let fokua = Self("fokua")
}

extension DeviceActivityEvent.Name {
    static let muga = Self("muga")
    static let abisua = Self("abisua")
}

extension ManagedSettingsStore.Name {
    static let muga = Self("muga")
    static let fokua = Self("fokua")
}

// MARK: - Biltegia (App Group-eko UserDefaults)

enum Biltegia {
    private static var d: UserDefaults { Partekatua.lehenespenak }

    private static func hautaketa(_ gakoa: String) -> FamilyActivitySelection {
        guard let datuak = d.data(forKey: gakoa),
              let h = try? JSONDecoder().decode(FamilyActivitySelection.self, from: datuak)
        else { return FamilyActivitySelection() }
        return h
    }

    private static func gorde(_ h: FamilyActivitySelection, _ gakoa: String) {
        d.set(try? JSONEncoder().encode(h), forKey: gakoa)
    }

    static var mugaHautaketa: FamilyActivitySelection {
        get { hautaketa("mugaHautaketa") }
        set { gorde(newValue, "mugaHautaketa") }
    }

    static var fokuaHautaketa: FamilyActivitySelection {
        get { hautaketa("fokuaHautaketa") }
        set { gorde(newValue, "fokuaHautaketa") }
    }

    static var mugaMinutuak: Int {
        get { let v = d.integer(forKey: "mugaMinutuak"); return v == 0 ? 60 : v }
        set { d.set(newValue, forKey: "mugaMinutuak") }
    }

    static var mugaAktibo: Bool {
        get { d.bool(forKey: "mugaAktibo") }
        set { d.set(newValue, forKey: "mugaAktibo") }
    }

    static var fokuaAmaiera: Date? {
        get { d.object(forKey: "fokuaAmaiera") as? Date }
        set { d.set(newValue, forKey: "fokuaAmaiera") }
    }

    static var fokuaHasiera: Date? {
        get { d.object(forKey: "fokuaHasiera") as? Date }
        set { d.set(newValue, forKey: "fokuaHasiera") }
    }

    static var fokuaAktibo: Bool {
        guard let amaiera = fokuaAmaiera else { return false }
        return amaiera > Date()
    }
}

// MARK: - Blokeoak

extension FamilyActivitySelection {
    var hutsik: Bool {
        applicationTokens.isEmpty && categoryTokens.isEmpty && webDomainTokens.isEmpty
    }

    var laburpena: String {
        var zatiak: [String] = []
        if !applicationTokens.isEmpty { zatiak.append("\(applicationTokens.count) aplikazio") }
        if !categoryTokens.isEmpty { zatiak.append("\(categoryTokens.count) kategoria") }
        if !webDomainTokens.isEmpty { zatiak.append("\(webDomainTokens.count) webgune") }
        return zatiak.isEmpty ? "Ezer ez aukeratuta" : zatiak.joined(separator: ", ")
    }
}

extension ManagedSettingsStore {
    func blokeatu(_ h: FamilyActivitySelection) {
        shield.applications = h.applicationTokens.isEmpty ? nil : h.applicationTokens
        shield.applicationCategories = h.categoryTokens.isEmpty ? nil : .specific(h.categoryTokens)
        shield.webDomains = h.webDomainTokens.isEmpty ? nil : h.webDomainTokens
        shield.webDomainCategories = h.categoryTokens.isEmpty ? nil : .specific(h.categoryTokens)
    }
}

// MARK: - Jakinarazpenak

enum Jakinarazpena {
    static func bidali(_ izenburua: String, _ testua: String, id: String) {
        let edukia = UNMutableNotificationContent()
        edukia.title = izenburua
        edukia.body = testua
        edukia.sound = .default
        UNUserNotificationCenter.current().add(
            UNNotificationRequest(identifier: id, content: edukia, trigger: nil)
        )
    }
}

// MARK: - Formatua

enum Formatua {
    static let euskara = Locale(identifier: "eu")

    /// 3 h 12 min · 45 min · < 1 min
    static func iraupena(_ s: TimeInterval) -> String {
        let minutuak = Int(s / 60)
        if minutuak < 1 { return "< 1 min" }
        let h = minutuak / 60, m = minutuak % 60
        if h == 0 { return "\(m) min" }
        return m == 0 ? "\(h) h" : "\(h) h \(m) min"
    }

    static func ordua(_ data: Date) -> String {
        data.formatted(Date.FormatStyle(date: .omitted, time: .shortened).locale(euskara))
    }
}
