# Erabilera (versión gratis) — Atajos + Scriptable

Monitor de uso del iPhone **en euskera, gratis y sin ordenador**.
Funciona con dos apps: **Atajos** (ya viene en el iPhone) y **Scriptable** (gratis en el App Store).

**Qué hace:**
- Tiempo de hoy en cada app y número de veces que la abres.
- Gráfica por horas y gráfica de los últimos 7 días.
- Aviso (notificación) cuando pasas el límite diario de una app.
- Widget para la pantalla de inicio.

Los datos se guardan solo en tu iPhone.

**Diferencias con la app completa:** solo mide las apps a las que les pongas la
automatización (paso 3), avisa pero no bloquea, y cada vez que abres o cierras
una de esas apps puede aparecer un pequeño aviso de Atajos arriba.

---

## 1. Instalar Scriptable

Descárgala gratis del App Store: busca **Scriptable**.

## 2. Instalar el script Erabilera

1. Abre Scriptable y pulsa **+** (arriba a la derecha).
2. Pega este código:
   ```js
   const u = "https://raw.githubusercontent.com/iraiazelaieta-arch/vibra/claude/awesome-galileo-9a1n76/ios/Scriptable/Erabilera.js"
   const k = await new Request(u).loadString()
   FileManager.local().writeString(module.filename.replace(/[^/]+$/, "") + "Erabilera.js", k)
   ```
3. Pulsa ▶︎ (abajo a la derecha). Después pulsa **Done**.
4. Cierra Scriptable del todo y vuelve a abrirla. Aparecerá el script **Erabilera**.
   El script que acabas de crear se puede borrar, o guardarlo para actualizar Erabilera en el futuro.

## 3. Crear una automatización por cada app que quieras medir

Ejemplo con Instagram (repítelo con TikTok, WhatsApp, YouTube…):

1. Abre **Atajos** → pestaña **Automatización** → **+** (o **Nueva automatización**).
2. Elige **App**.
3. Pulsa **Elegir**, selecciona **Instagram** y pulsa **OK**.
4. Marca **Se abre** y también **Se cierra**.
5. Marca **Ejecutar inmediatamente** y pulsa **Siguiente**.
6. Pulsa **Nueva acción en blanco**, busca **Scriptable** y elige **Run Script**.
7. En *Script* elige **Erabilera**.
8. Pulsa la flechita **>** de la acción:
   - **Parameter**: escribe `Instagram`, igual que se llama la app.
   - Desactiva **Show When Run**, para que no se abra Scriptable.
9. Pulsa **OK** o **Hecho**.

> **Importante:** pon una automatización **por cada app** y escribe el nombre en
> *Parameter*. Si metes varias apps en la misma automatización, no se puede
> saber cuál se ha abierto.

## 4. Ver el informe

- Abre Scriptable y pulsa **Erabilera**.
- **Widget:** en la pantalla de inicio, mantén pulsado → **+** → **Scriptable** →
  elige el tamaño → toca el widget → *Script*: **Erabilera**.

## 5. Cambiar los límites

En Scriptable abre el código de Erabilera (mantén pulsado → *Edit*) y cambia
las primeras líneas:

```js
const MUGAK = {
  Instagram: 30,   // minutos al día
  TikTok: 30,
  YouTube: 60,
}
```

El nombre tiene que ser igual que el que pusiste en *Parameter*.
Para quitar el límite de una app, borra su línea.
