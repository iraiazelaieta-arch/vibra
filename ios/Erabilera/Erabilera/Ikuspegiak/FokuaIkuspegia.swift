import FamilyControls
import SwiftUI

struct FokuaIkuspegia: View {
    private let aukerak = [25, 45, 60, 90, 120]

    @State private var hautaketa = Biltegia.fokuaHautaketa
    @State private var minutuak = 25
    @State private var amaiera: Date? = Biltegia.fokuaAmaiera
    @State private var hautatzailea = false
    @State private var errorea: String?
    @Environment(\.scenePhase) private var fasea

    var body: some View {
        NavigationStack {
            Group {
                if let amaiera, amaiera > Date() {
                    martxanIkuspegia(amaiera)
                } else {
                    prestatuIkuspegia
                }
            }
            .navigationTitle("Fokua")
            .familyActivityPicker(isPresented: $hautatzailea, selection: $hautaketa)
            .onChange(of: hautaketa) { _, berria in Biltegia.fokuaHautaketa = berria }
            .onAppear(perform: freskatu)
            .onChange(of: fasea) { _, berria in if berria == .active { freskatu() } }
        }
    }

    private func freskatu() {
        Kudeatzailea.fokuaGarbituIraungiBada()
        amaiera = Biltegia.fokuaAmaiera
    }

    // MARK: Prest

    private var prestatuIkuspegia: some View {
        Form {
            Section {
                Button {
                    hautatzailea = true
                } label: {
                    HStack {
                        Label("Distrakzioak", systemImage: "square.grid.2x2")
                        Spacer()
                        Text(hautaketa.laburpena).foregroundStyle(.secondary).font(.subheadline)
                    }
                }
            } header: {
                Text("Zer blokeatu")
            } footer: {
                Text("Adibidez: sare sozialak, jokoak, bideoak…")
            }

            Section("Iraupena") {
                Picker("Iraupena", selection: $minutuak) {
                    ForEach(aukerak, id: \.self) { m in
                        Text(Formatua.iraupena(TimeInterval(m * 60))).tag(m)
                    }
                }
                .pickerStyle(.segmented)
            }

            Section {
                Button {
                    do {
                        amaiera = try Kudeatzailea.fokuaHasi(minutuak: minutuak)
                        errorea = nil
                    } catch {
                        errorea = "Ezin izan da fokua hasi: \(error.localizedDescription)"
                    }
                } label: {
                    Label("Hasi fokua", systemImage: "play.fill")
                        .font(.headline)
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .listRowInsets(EdgeInsets())
                .disabled(hautaketa.hutsik)
            }

            if let errorea {
                Section { Text(errorea).foregroundStyle(.red) }
            }
        }
    }

    // MARK: Martxan

    private func martxanIkuspegia(_ amaiera: Date) -> some View {
        VStack(spacing: 32) {
            Spacer()
            TimelineView(.periodic(from: .now, by: 1)) { testuingurua in
                let falta = max(0, amaiera.timeIntervalSince(testuingurua.date))
                let hasiera = Biltegia.fokuaHasiera ?? amaiera.addingTimeInterval(-Double(minutuak * 60))
                let guztira = max(amaiera.timeIntervalSince(hasiera), 1)
                ZStack {
                    Circle().stroke(.indigo.opacity(0.15), lineWidth: 18)
                    Circle()
                        .trim(from: 0, to: min(1, falta / guztira))
                        .stroke(.indigo.gradient, style: StrokeStyle(lineWidth: 18, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                        .animation(.linear(duration: 1), value: falta)
                    VStack(spacing: 6) {
                        Text(Duration.seconds(falta).formatted(.time(pattern: falta >= 3600 ? .hourMinuteSecond : .minuteSecond)))
                            .font(.system(size: 52, weight: .bold, design: .rounded))
                            .monospacedDigit()
                        Text("\(Formatua.ordua(amaiera)) arte")
                            .foregroundStyle(.secondary)
                    }
                }
                .frame(width: 270, height: 270)
                .onChange(of: falta <= 0) { _, amaituta in
                    if amaituta { freskatu() }
                }
            }

            Text("Distrakzioak blokeatuta daude. Arnasa hartu eta jarraitu 💪")
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)
                .padding(.horizontal)

            Spacer()

            Button(role: .destructive) {
                Kudeatzailea.fokuaAmaitu()
                self.amaiera = nil
            } label: {
                Text("Amaitu orain").frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            .controlSize(.large)
            .padding()
        }
    }
}
