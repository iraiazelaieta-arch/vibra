import SwiftUI

struct OngiEtorriIkuspegia: View {
    @Environment(Baimena.self) private var baimena
    @State private var eskatzen = false

    var body: some View {
        VStack(spacing: 28) {
            Spacer()
            Image(systemName: "chart.bar.xaxis")
                .font(.system(size: 72, weight: .semibold))
                .foregroundStyle(.indigo.gradient)

            VStack(spacing: 10) {
                Text("Ongi etorri Erabilerara")
                    .font(.largeTitle.bold())
                    .multilineTextAlignment(.center)
                Text("Ikusi zenbat denbora ematen duzun mugikorrean, jarri mugak aplikazioei eta sartu fokuan.")
                    .font(.body)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
            }

            VStack(alignment: .leading, spacing: 14) {
                Ezaugarria(ikonoa: "chart.bar.fill", testua: "Pantaila-denbora, jasotzeak eta jakinarazpenak")
                Ezaugarria(ikonoa: "hourglass", testua: "Eguneko mugak aplikazioei")
                Ezaugarria(ikonoa: "target", testua: "Fokua: blokeatu distrakzioak denbora batez")
                Ezaugarria(ikonoa: "lock.shield.fill", testua: "Datuak zure iPhonean geratzen dira, beti")
            }
            .padding()
            .background(.background.secondary, in: RoundedRectangle(cornerRadius: 16))

            Spacer()

            if let errorea = baimena.errorea {
                Text(errorea).font(.footnote).foregroundStyle(.red).multilineTextAlignment(.center)
            }

            Button {
                eskatzen = true
                Task {
                    await baimena.eskatu()
                    eskatzen = false
                }
            } label: {
                HStack {
                    if eskatzen { ProgressView().tint(.white) }
                    Text("Hasi")
                }
                .font(.headline)
                .frame(maxWidth: .infinity)
                .padding(.vertical, 6)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
            .disabled(eskatzen)

            Text("iOS-ek Pantaila-denborarako baimena eskatuko dizu. Face ID edo kodea erabiliko duzu baieztatzeko.")
                .font(.caption)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(24)
    }
}

private struct Ezaugarria: View {
    let ikonoa: String
    let testua: String

    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: ikonoa)
                .foregroundStyle(.indigo)
                .frame(width: 28)
            Text(testua)
            Spacer(minLength: 0)
        }
    }
}
