import Charts
import FamilyControls
import ManagedSettings
import SwiftUI

// MARK: - Gaur

struct GaurIkuspegia: View {
    let laburpena: Laburpena

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Goiburua(izenburua: "Gaur pantailan", balioa: Formatua.iraupena(laburpena.guztira))

                HStack(spacing: 12) {
                    Datua(ikonoa: "hand.tap.fill", izenburua: "Jasotzeak", balioa: "\(laburpena.jasotzeak)")
                    Datua(ikonoa: "bell.badge.fill", izenburua: "Jakinarazpenak", balioa: "\(laburpena.jakinarazpenak)")
                    Datua(
                        ikonoa: "sunrise.fill",
                        izenburua: "Lehen jasotzea",
                        balioa: laburpena.lehenJasotzea.map(Formatua.ordua) ?? "—"
                    )
                }

                Txartela(izenburua: "Orduka") {
                    Chart(laburpena.barrak) { b in
                        BarMark(
                            x: .value("Ordua", b.hasiera, unit: .hour),
                            y: .value("Minutuak", b.iraupena / 60)
                        )
                        .foregroundStyle(Color.indigo.gradient)
                        .cornerRadius(3)
                    }
                    .chartXAxis {
                        AxisMarks(values: .stride(by: .hour, count: 6)) { _ in
                            AxisGridLine()
                            AxisValueLabel(format: .dateTime.hour())
                        }
                    }
                    .chartYAxis {
                        AxisMarks { _ in AxisGridLine(); AxisValueLabel() }
                    }
                    .frame(height: 160)
                }

                AplikazioZerrenda(aplikazioak: laburpena.aplikazioak)
                KategoriaZerrenda(kategoriak: laburpena.kategoriak, guztira: laburpena.guztira)
            }
            .padding()
        }
        .environment(\.locale, Formatua.euskara)
    }
}

// MARK: - Astea

struct AsteaIkuspegia: View {
    let laburpena: Laburpena

    private var batezbestekoa: TimeInterval {
        let egunak = max(laburpena.barrak.count, 1)
        return laburpena.guztira / Double(egunak)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Goiburua(izenburua: "Eguneko batez bestekoa", balioa: Formatua.iraupena(batezbestekoa))

                HStack(spacing: 12) {
                    Datua(ikonoa: "clock.fill", izenburua: "Astean", balioa: Formatua.iraupena(laburpena.guztira))
                    Datua(ikonoa: "hand.tap.fill", izenburua: "Jasotzeak", balioa: "\(laburpena.jasotzeak)")
                    Datua(ikonoa: "bell.badge.fill", izenburua: "Jakinarazp.", balioa: "\(laburpena.jakinarazpenak)")
                }

                Txartela(izenburua: "Egunka") {
                    Chart {
                        ForEach(laburpena.barrak) { b in
                            BarMark(
                                x: .value("Eguna", b.hasiera, unit: .day),
                                y: .value("Orduak", b.iraupena / 3600)
                            )
                            .foregroundStyle(Color.teal.gradient)
                            .cornerRadius(4)
                        }
                        RuleMark(y: .value("Batez bestekoa", batezbestekoa / 3600))
                            .foregroundStyle(.secondary)
                            .lineStyle(StrokeStyle(lineWidth: 1, dash: [4]))
                    }
                    .chartXAxis {
                        AxisMarks(values: .stride(by: .day)) { _ in
                            AxisValueLabel(format: .dateTime.weekday(.abbreviated))
                        }
                    }
                    .frame(height: 180)
                }

                AplikazioZerrenda(aplikazioak: laburpena.aplikazioak)
                KategoriaZerrenda(kategoriak: laburpena.kategoriak, guztira: laburpena.guztira)
            }
            .padding()
        }
        .environment(\.locale, Formatua.euskara)
    }
}

// MARK: - Osagaiak

private struct Goiburua: View {
    let izenburua: String
    let balioa: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(izenburua).font(.subheadline).foregroundStyle(.secondary)
            Text(balioa).font(.system(size: 44, weight: .bold, design: .rounded))
        }
    }
}

private struct Datua: View {
    let ikonoa: String
    let izenburua: String
    let balioa: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Image(systemName: ikonoa).foregroundStyle(.indigo)
            Text(balioa).font(.title3.bold()).lineLimit(1).minimumScaleFactor(0.6)
            Text(izenburua).font(.caption).foregroundStyle(.secondary).lineLimit(1)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(.background.secondary, in: RoundedRectangle(cornerRadius: 14))
    }
}

private struct Txartela<Edukia: View>: View {
    let izenburua: String
    @ViewBuilder let edukia: Edukia

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(izenburua).font(.headline)
            edukia
        }
        .padding()
        .background(.background.secondary, in: RoundedRectangle(cornerRadius: 16))
    }
}

private struct AplikazioZerrenda: View {
    let aplikazioak: [AplikazioErabilera]

    var body: some View {
        Txartela(izenburua: "Aplikazio erabilienak") {
            if aplikazioak.isEmpty {
                Text("Oraindik ez dago daturik.").foregroundStyle(.secondary)
            }
            let gehienez = aplikazioak.first?.iraupena ?? 1
            ForEach(aplikazioak.prefix(12)) { app in
                HStack(spacing: 12) {
                    Group {
                        if let tokena = app.tokena {
                            Label(tokena).labelStyle(.iconOnly)
                        } else {
                            Image(systemName: "app.fill").foregroundStyle(.secondary)
                        }
                    }
                    .frame(width: 30, height: 30)

                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(app.izena).lineLimit(1)
                            Spacer()
                            Text(Formatua.iraupena(app.iraupena)).foregroundStyle(.secondary).monospacedDigit()
                        }
                        .font(.subheadline)
                        GeometryReader { g in
                            Capsule().fill(Color.indigo.opacity(0.8))
                                .frame(width: max(4, g.size.width * app.iraupena / max(gehienez, 1)))
                        }
                        .frame(height: 5)
                        if app.jasotzeak > 0 || app.jakinarazpenak > 0 {
                            Text("\(app.jasotzeak) jasotze · \(app.jakinarazpenak) jakinarazpen")
                                .font(.caption2).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
    }
}

private struct KategoriaZerrenda: View {
    let kategoriak: [KategoriaErabilera]
    let guztira: TimeInterval

    var body: some View {
        if !kategoriak.isEmpty {
            Txartela(izenburua: "Kategoriak") {
                ForEach(kategoriak) { k in
                    HStack {
                        Text(k.izena)
                        Spacer()
                        Text(Formatua.iraupena(k.iraupena)).foregroundStyle(.secondary).monospacedDigit()
                        if guztira > 0 {
                            Text("\(Int((k.iraupena / guztira * 100).rounded()))%")
                                .font(.caption).foregroundStyle(.tertiary)
                                .frame(width: 40, alignment: .trailing)
                        }
                    }
                    .font(.subheadline)
                }
            }
        }
    }
}
