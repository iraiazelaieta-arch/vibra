import DeviceActivity
import Foundation
import SwiftUI

// App nagusiak eskatzen dituen txostenak eta luzapenak marrazten dituenak.
extension DeviceActivityReport.Context {
    static let gaur = Self("gaur")
    static let astea = Self("astea")
}

enum Iragazkiak {
    /// Gaurko datuak, orduka.
    static func gaur() -> DeviceActivityFilter {
        let egutegia = Calendar.current
        let hasiera = egutegia.startOfDay(for: Date())
        let amaiera = egutegia.date(byAdding: .day, value: 1, to: hasiera)!
        return DeviceActivityFilter(
            segment: .hourly(during: DateInterval(start: hasiera, end: amaiera)),
            users: .all,
            devices: .init([.iPhone])
        )
    }

    /// Azken 7 egunak, egunka.
    static func astea() -> DeviceActivityFilter {
        let egutegia = Calendar.current
        let gaur = egutegia.startOfDay(for: Date())
        let hasiera = egutegia.date(byAdding: .day, value: -6, to: gaur)!
        let amaiera = egutegia.date(byAdding: .day, value: 1, to: gaur)!
        return DeviceActivityFilter(
            segment: .daily(during: DateInterval(start: hasiera, end: amaiera)),
            users: .all,
            devices: .init([.iPhone])
        )
    }
}
