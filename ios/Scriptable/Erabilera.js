// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: deep-purple; icon-glyph: chart-bar;

// ─────────────────────────────────────────────────────────────
//  ERABILERA — mugikorraren erabilera, euskaraz (Scriptable)
//
//  Atajos/Shortcuts-eko automatizazio batek script hau exekutatzen du
//  aplikazio bat ireki edo ixten duzunean, aplikazioaren izena
//  parametro gisa pasatuz. Scriptable-n irekitzean txostena erakusten du,
//  eta pantaila nagusian widget gisa ere erabil daiteke.
//
//  Datuak zure iPhonean bakarrik gordetzen dira.
// ─────────────────────────────────────────────────────────────

// ── EZARPENAK (aldatu nahi baduzu) ──────────────────────────
// Eguneko muga aplikazio bakoitzeko, minututan. Gainditzean jakinarazpena.
const MUGAK = {
  Instagram: 30,
  TikTok: 30,
  YouTube: 60,
}
// Saio bat ezin da hau baino luzeagoa izan (minutu). Itxiera galtzen bada ere.
const SAIO_MAX_MIN = 180
// Zenbat egunetako datuak gorde.
const EGUNAK_GORDE = 35
// ────────────────────────────────────────────────────────────

const FITXATEGIA = "erabilera-datuak.json"
const MIN = 60 * 1000
const EGUN_IZENAK = ["Ig", "Al", "Ar", "Az", "Og", "Ol", "Lr"]

// ── Datuen logika (Scriptable gabe ere probatu daiteke) ─────

function hutsa() {
  return { irekita: null, azkenItxiera: null, saioak: [], abisatuta: {} }
}

/** Aplikazio baten gertaera bat erregistratu (irekita ↔ itxita txandaka). */
function gertaera(d, app, orain) {
  app = String(app).trim()
  if (!app) return "ezikusi"

  // Beste app bat ireki denean automatikoki itxi dugu; haren «itxi» berandua ez kontatu.
  if (d.azkenItxiera && d.azkenItxiera.app === app && orain - d.azkenItxiera.t < 8000) {
    d.azkenItxiera = null
    return "ezikusi"
  }

  const ir = d.irekita
  if (ir && ir.app === app && orain - ir.hasi <= SAIO_MAX_MIN * MIN) {
    d.saioak.push({ a: app, h: ir.hasi, b: orain })
    d.irekita = null
    d.azkenItxiera = null
    return "itxi"
  }

  if (ir) {
    // Aurreko saioa ez zen itxi: orain arte (edo gehienezkora arte) kontatu.
    const b = Math.min(orain, ir.hasi + SAIO_MAX_MIN * MIN)
    d.saioak.push({ a: ir.app, h: ir.hasi, b })
    if (ir.app !== app) d.azkenItxiera = { app: ir.app, t: orain }
  }
  d.irekita = { app, hasi: orain }
  return "ireki"
}

function garbitu(d, orain) {
  const muga = orain - EGUNAK_GORDE * 24 * 60 * MIN
  d.saioak = d.saioak.filter((s) => s.b >= muga)
  const gaur = egunHasiera(orain)
  for (const k of Object.keys(d.abisatuta)) if (!k.startsWith(gaur + ":")) delete d.abisatuta[k]
}

function egunHasiera(t) {
  const x = new Date(t)
  x.setHours(0, 0, 0, 0)
  return x.getTime()
}

function egunaGehitu(t, n) {
  const x = new Date(t)
  x.setDate(x.getDate() + n)
  return x.getTime()
}

/** Saioak [hasi, amaitu) tartera moztuta, irekita dagoena barne. */
function saioakTartean(d, hasi, amaitu, orain) {
  const guztiak = d.saioak.slice()
  if (d.irekita) {
    guztiak.push({ a: d.irekita.app, h: d.irekita.hasi, b: Math.min(orain, d.irekita.hasi + SAIO_MAX_MIN * MIN), irekita: true })
  }
  const emaitza = []
  for (const s of guztiak) {
    const h = Math.max(s.h, hasi), b = Math.min(s.b, amaitu)
    if (b > h || (s.h >= hasi && s.h < amaitu)) emaitza.push({ a: s.a, h, b: Math.max(h, b), hasieraTartean: s.h >= hasi && s.h < amaitu })
  }
  return emaitza
}

function egunekoLaburpena(d, eguna, orain) {
  const hasi = egunHasiera(eguna), amaitu = egunaGehitu(hasi, 1)
  const saioak = saioakTartean(d, hasi, amaitu, orain)
  const appak = {}
  const orduak = new Array(24).fill(0)
  let guztira = 0, irekierak = 0
  for (const s of saioak) {
    const iraupena = s.b - s.h
    guztira += iraupena
    const a = (appak[s.a] = appak[s.a] || { izena: s.a, denbora: 0, irekierak: 0 })
    a.denbora += iraupena
    if (s.hasieraTartean) { a.irekierak++; irekierak++ }
    // Orduka banatu
    let t = s.h
    while (t < s.b) {
      const ordua = new Date(t).getHours()
      const orduAmaiera = new Date(t).setMinutes(60, 0, 0)
      const zatia = Math.min(s.b, orduAmaiera) - t
      orduak[ordua] += zatia
      t += zatia
    }
  }
  const zerrenda = Object.values(appak).sort((x, y) => y.denbora - x.denbora)
  return { guztira, irekierak, appak: zerrenda, orduak }
}

function astekoLaburpena(d, orain) {
  const gaur = egunHasiera(orain)
  const egunak = []
  for (let i = 6; i >= 0; i--) {
    const e = egunaGehitu(gaur, -i)
    const l = egunekoLaburpena(d, e, orain)
    egunak.push({ eguna: e, guztira: l.guztira, irekierak: l.irekierak })
  }
  return egunak
}

function iraupena(ms) {
  const m = Math.floor(ms / MIN)
  if (m < 1) return "< 1 min"
  const h = Math.floor(m / 60), r = m % 60
  if (!h) return `${m} min`
  return r ? `${h} h ${r} min` : `${h} h`
}

function mugaGainditua(d, app, orain) {
  const muga = MUGAK[app]
  if (!muga) return null
  const l = egunekoLaburpena(d, orain, orain)
  const a = l.appak.find((x) => x.izena === app)
  const denbora = a ? a.denbora : 0
  return denbora >= muga * MIN ? { muga, denbora } : null
}

// ── HTML txostena ───────────────────────────────────────────

function esc(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]))
}

function txostenaHTML(d, orain) {
  const gaur = egunekoLaburpena(d, orain, orain)
  const astea = astekoLaburpena(d, orain)
  const asteGuztira = astea.reduce((s, e) => s + e.guztira, 0)
  const egunMax = Math.max(1, ...astea.map((e) => e.guztira))
  const orduMax = Math.max(1, ...gaur.orduak)
  const appMax = Math.max(1, ...gaur.appak.map((a) => a.denbora))
  const egunakDatuekin = astea.filter((e) => e.guztira > 0).length || 1

  const orduBarrak = gaur.orduak.map((v, i) => `
    <div class="b"><div class="bb" style="height:${(v / orduMax) * 100}%"></div>
    <span>${i % 6 === 0 ? i : ""}</span></div>`).join("")

  const egunBarrak = astea.map((e) => `
    <div class="b"><small>${e.guztira ? Math.round(e.guztira / 36e5 * 10) / 10 + "h" : ""}</small>
    <div class="bb ${e.eguna === egunHasiera(orain) ? "gaur" : ""}" style="height:${(e.guztira / egunMax) * 100}%"></div>
    <span>${EGUN_IZENAK[new Date(e.eguna).getDay()]}</span></div>`).join("")

  const appZerrenda = gaur.appak.length
    ? gaur.appak.map((a) => {
        const muga = MUGAK[a.izena]
        const gainditua = muga && a.denbora >= muga * MIN
        return `<div class="app">
          <div class="lerroa"><b>${esc(a.izena)}</b><span class="${gainditua ? "gorria" : ""}">${iraupena(a.denbora)}${muga ? ` / ${muga} min` : ""}</span></div>
          <div class="barra"><div style="width:${(a.denbora / appMax) * 100}%" class="${gainditua ? "gorria-bg" : ""}"></div></div>
          <small>${a.irekierak} aldiz ireki</small></div>`
      }).join("")
    : `<p class="gris">Oraindik ez dago daturik gaur. Ireki automatizazioa duen aplikazioren bat.</p>`

  const irekitaOrain = d.irekita ? `<p class="gris">Orain irekita: <b>${esc(d.irekita.app)}</b></p>` : ""

  return `<!doctype html><html lang="eu"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#f2f2f7;--card:#fff;--txt:#111;--gris:#8e8e93;--a:#5856d6;--b:#30b0c7}
@media (prefers-color-scheme:dark){:root{--bg:#000;--card:#1c1c1e;--txt:#fff}}
*{box-sizing:border-box}body{margin:0;padding:16px 16px 40px;font:16px -apple-system,system-ui,sans-serif;background:var(--bg);color:var(--txt)}
h1{font-size:15px;color:var(--gris);font-weight:600;margin:8px 0 0}
.handia{font-size:46px;font-weight:800;margin:2px 0 12px;letter-spacing:-1px}
.txartelak{display:flex;gap:10px;margin-bottom:14px}
.t{flex:1;background:var(--card);border-radius:14px;padding:12px}.t b{display:block;font-size:19px;white-space:nowrap}.t span{font-size:12px;color:var(--gris)}
.card{background:var(--card);border-radius:16px;padding:14px;margin-bottom:14px}
h2{font-size:17px;margin:0 0 10px}
.grafikoa{display:flex;align-items:flex-end;gap:3px;height:130px}
.b{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
.bb{width:100%;min-height:2px;border-radius:4px 4px 2px 2px;background:linear-gradient(var(--a),var(--b))}
.bb.gaur{background:linear-gradient(#ff9f0a,#ff375f)}
.b span{font-size:11px;color:var(--gris);height:16px;margin-top:4px}.b small{font-size:10px;color:var(--gris)}
.app{margin:10px 0}.lerroa{display:flex;justify-content:space-between;font-size:15px}
.lerroa span{color:var(--gris)}.app small{color:var(--gris);font-size:12px}
.barra{height:6px;background:rgba(127,127,127,.15);border-radius:3px;margin:5px 0 3px}
.barra div{height:100%;border-radius:3px;background:linear-gradient(90deg,var(--a),var(--b))}
.gorria{color:#ff3b30!important}.gorria-bg{background:#ff3b30!important}.gris{color:var(--gris);font-size:14px}
</style></head><body>
<h1>Gaur pantailan</h1>
<div class="handia">${iraupena(gaur.guztira)}</div>
<div class="txartelak">
  <div class="t"><b>${gaur.irekierak}</b><span>Irekierak</span></div>
  <div class="t"><b>${gaur.appak.length}</b><span>Aplikazio</span></div>
  <div class="t"><b>${iraupena(asteGuztira / egunakDatuekin)}</b><span>Batez bestekoa</span></div>
</div>
${irekitaOrain}
<div class="card"><h2>Orduka</h2><div class="grafikoa">${orduBarrak}</div></div>
<div class="card"><h2>Aplikazioak gaur</h2>${appZerrenda}</div>
<div class="card"><h2>Azken 7 egunak · ${iraupena(asteGuztira)}</h2><div class="grafikoa">${egunBarrak}</div></div>
<p class="gris">Atajos-en automatizazioa duten aplikazioak bakarrik neurtzen dira. Datuak iPhone honetan bakarrik daude.</p>
</body></html>`
}

// ── Scriptable ──────────────────────────────────────────────

function fitxategiBidea() {
  const fm = FileManager.local()
  return fm.joinPath(fm.documentsDirectory(), FITXATEGIA)
}

function kargatu() {
  const fm = FileManager.local()
  const p = fitxategiBidea()
  if (!fm.fileExists(p)) return hutsa()
  try { return Object.assign(hutsa(), JSON.parse(fm.readString(p))) } catch (e) { return hutsa() }
}

function gorde(d) {
  FileManager.local().writeString(fitxategiBidea(), JSON.stringify(d))
}

async function jakinarazi(izenburua, testua) {
  const n = new Notification()
  n.title = izenburua
  n.body = testua
  await n.schedule()
}

function widgetaSortu(d, orain) {
  const l = egunekoLaburpena(d, orain, orain)
  const w = new ListWidget()
  const g = new LinearGradient()
  g.colors = [new Color("#5856d6"), new Color("#30b0c7")]
  g.locations = [0, 1]
  w.backgroundGradient = g
  w.setPadding(14, 14, 14, 14)

  const izenb = w.addText("GAUR")
  izenb.font = Font.semiboldSystemFont(11)
  izenb.textColor = new Color("#ffffff", 0.8)
  const guztira = w.addText(iraupena(l.guztira))
  guztira.font = Font.boldRoundedSystemFont(26)
  guztira.textColor = Color.white()
  guztira.minimumScaleFactor = 0.6
  w.addSpacer(6)

  const kopurua = config.widgetFamily === "small" ? 3 : 4
  for (const a of l.appak.slice(0, kopurua)) {
    const t = w.addText(`${a.izena} · ${iraupena(a.denbora)}`)
    t.font = Font.mediumSystemFont(12)
    t.textColor = Color.white()
    t.lineLimit = 1
  }
  if (!l.appak.length) {
    const t = w.addText("Daturik ez oraindik")
    t.font = Font.systemFont(12)
    t.textColor = new Color("#ffffff", 0.8)
  }
  w.addSpacer()
  const oina = w.addText(`${l.irekierak} irekiera`)
  oina.font = Font.systemFont(10)
  oina.textColor = new Color("#ffffff", 0.75)
  w.refreshAfterDate = new Date(Date.now() + 15 * MIN)
  return w
}

async function nagusia() {
  const orain = Date.now()
  const d = kargatu()
  garbitu(d, orain)

  const parametroa =
    (typeof args !== "undefined" && (args.shortcutParameter || (args.plainTexts && args.plainTexts[0]))) || null

  if (parametroa) {
    // Atajos-etik: gertaera erregistratu, eta beharrezkoa bada abisatu.
    const app = String(parametroa).trim()
    const mota = gertaera(d, app, orain)
    const gainditua = mugaGainditua(d, app, orain)
    if (gainditua) {
      const gakoa = `${egunHasiera(orain)}:${app}`
      if (mota === "ireki" || !d.abisatuta[gakoa]) {
        d.abisatuta[gakoa] = true
        await jakinarazi(
          "Gaurko muga gainditu duzu ⏳",
          `${app}: ${iraupena(gainditua.denbora)} gaur (muga: ${gainditua.muga} min).`
        )
      }
    }
    gorde(d)
    Script.setShortcutOutput(mota)
  } else if (config.runsInWidget) {
    gorde(d)
    Script.setWidget(widgetaSortu(d, orain))
  } else {
    gorde(d)
    const wv = new WebView()
    await wv.loadHTML(txostenaHTML(d, orain))
    await wv.present(true)
  }
  Script.complete()
}

if (typeof module !== "undefined" && module.exports && typeof FileManager === "undefined") {
  // Node-en probak egiteko
  module.exports = { hutsa, gertaera, garbitu, egunekoLaburpena, astekoLaburpena, iraupena, txostenaHTML, mugaGainditua, MIN }
} else {
  await nagusia()
}
