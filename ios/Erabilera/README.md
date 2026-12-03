# Erabilera — monitor de uso del iPhone, en euskera

App nativa (SwiftUI) que usa las APIs oficiales de **Tiempo de uso** de Apple
(`FamilyControls`, `DeviceActivity`, `ManagedSettings`). Todo en euskera.

## Qué hace

| Pestaña | Funciones |
|---|---|
| **Erabilera** | Tiempo de pantalla de hoy (por horas) y de los últimos 7 días (por días, con media), veces que coges el móvil (*jasotzeak*), notificaciones, primera vez que lo coges, apps más usadas con icono y categorías. |
| **Mugak** | Límite diario para las apps/categorías/webs que elijas. 5 min antes te avisa; al llegar al límite las bloquea hasta medianoche con una pantalla propia en euskera. Botón de emergencia «Gaurkoz desblokeatu». |
| **Fokua** | Modo concentración: bloquea distracciones durante 25 min – 2 h con cuenta atrás. Se desbloquea solo al terminar. |
| **Gailua** | Batería, modo ahorro, almacenamiento, RAM, temperatura, versión de iOS y tiempo desde el último reinicio. |

Los datos de uso **nunca salen del iPhone**: iOS solo se los da a la extensión
`ErabileraTxostena`, que los dibuja dentro de la app.

## Estructura

```
ios/Erabilera/
├── project.yml               ← definición del proyecto (XcodeGen)
├── Erabilera/                ← app principal (pestañas, ajustes)
├── Partekatua/               ← código compartido (almacén, nombres, formato)
├── PartekatuaTxostena/       ← contextos/filtros del informe
├── ErabileraTxostena/        ← extensión: informe de uso (gráficas, apps)
├── ErabileraMonitorea/       ← extensión: aplica límites y fin de fokua en segundo plano
├── ErabileraBlokeoa/         ← extensión: pantalla de bloqueo en euskera
└── ErabileraBlokeoEkintza/   ← extensión: botón «Ados» de la pantalla de bloqueo
```

## Cómo instalarla en tu iPhone

Necesitas un **Mac con Xcode 16 o superior** y tu iPhone con **iOS 17+**.

1. Instala XcodeGen y genera el proyecto:
   ```bash
   brew install xcodegen
   ```
   ```bash
   cd ios/Erabilera && xcodegen
   ```
2. Abre `Erabilera.xcodeproj`.
3. En `project.yml` cambia `BUNDLE_PREFIX` (por ejemplo `eus.tunombre`) y vuelve a
   ejecutar `xcodegen`. O, en Xcode, en cada uno de los 5 *targets* →
   *Signing & Capabilities* → elige tu **Team**.
4. Conecta el iPhone por cable, actívale el **Modo desarrollador**
   (Ajustes → Privacidad y seguridad) y pulsa ▶︎ en Xcode.
5. Al abrir la app pulsa **Hasi** y acepta el permiso de Tiempo de uso.

### Cuenta de Apple

- La capacidad **Family Controls** funciona en desarrollo, pero es posible que
  Xcode exija una cuenta de **Apple Developer de pago** (99 €/año) para firmarla;
  con una cuenta gratuita, la app caduca a los 7 días y hay que volver a instalarla.
- Para pasarla por **TestFlight/App Store** Apple pide solicitar la
  *Family Controls (Distribution) entitlement* en developer.apple.com.

## Limitaciones de iOS (no se pueden evitar)

- Apple no deja leer los datos de uso como números dentro de la app: solo
  mostrarlos dentro de la extensión de informe. Por eso no se pueden exportar.
- El selector de apps (FamilyActivityPicker) sale en el idioma del sistema.
- Los informes a veces tardan unos segundos en aparecer o salen en blanco la
  primera vez; cambia de pestaña y vuelve.

## Compilación automática

`.github/workflows/ios.yml` compila la app (sin firmar) en un Mac de GitHub
cada vez que cambia algo en `ios/`, para detectar errores.
