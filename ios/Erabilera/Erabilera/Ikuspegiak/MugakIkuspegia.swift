import FamilyControls
import SwiftUI

struct MugakIkuspegia: View {
    @State private var hautaketa = Biltegia.mugaHautaketa
    @State private var minutuak = Biltegia.mugaMinutuak
    @State private var aktibo = Biltegia.mugaAktibo
    @State private var hautatzailea = false
    @State private var errorea: String?
    @State private var desblokeatuta = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Button {
                        hautatzailea = true
                    } label: {
                        HStack {
                            Label("Aukeratu aplikazioak", systemImage: "square.grid.2x2")
                            Spacer()
                            Text(hautaketa.laburpena).foregroundStyle(.secondary).font(.subheadline)
                        }
                    }
                } header: {
                    Text("Zer mugatu")
                } footer: {
                    Text("Aukeratu aplikazio, kategoria edo webgune bakoitza. Denbora guztien artean batzen da.")
                }

                Section("Eguneko muga") {
                    Stepper(value: $minutuak, in: 5...480, step: 5) {
                        HStack {
                            Image(systemName: "clock")
                            Text(Formatua.iraupena(TimeInterval(minutuak * 60)))
                                .font(.title3.bold())
                                .monospacedDigit()
                        }
                    }
                    HStack {
                        ForEach([15, 30, 60, 120], id: \.self) { m in
                            Button(Formatua.iraupena(TimeInterval(m * 60))) { minutuak = m }
                                .buttonStyle(.bordered)
                                .tint(minutuak == m ? .indigo : .gray)
                                .font(.caption)
                        }
                    }
                }

                Section {
                    Toggle("Muga aktibatuta", isOn: $aktibo)
                        .disabled(hautaketa.hutsik)
                } footer: {
                    Text("Muga betetzean aplikazioak blokeatuko dira gauerdira arte. 5 minutu lehenago abisua jasoko duzu.")
                }

                if aktibo {
                    Section {
                        Button("Gaurkoz desblokeatu", role: .destructive) {
                            Kudeatzailea.gaurkozDesblokeatu()
                            desblokeatuta = true
                        }
                    } footer: {
                        Text(desblokeatuta ? "Desblokeatuta. Bihar muga berriro aplikatuko da." : "Larrialdietarako. Saiatu ez erabiltzen 😉")
                    }
                }

                if let errorea {
                    Section { Text(errorea).foregroundStyle(.red) }
                }
            }
            .navigationTitle("Mugak")
            .familyActivityPicker(isPresented: $hautatzailea, selection: $hautaketa)
            .onChange(of: hautaketa) { _, berria in
                Biltegia.mugaHautaketa = berria
                if berria.hutsik { aktibo = false }
                aplikatu()
            }
            .onChange(of: minutuak) { _, berria in
                Biltegia.mugaMinutuak = berria
                aplikatu()
            }
            .onChange(of: aktibo) { _, berria in
                Biltegia.mugaAktibo = berria
                aplikatu()
            }
        }
    }

    private func aplikatu() {
        do {
            try Kudeatzailea.mugaAplikatu()
            errorea = nil
        } catch {
            errorea = "Ezin izan da muga programatu: \(error.localizedDescription)"
        }
    }
}
