# ÉIDOLON LAB ∃ — Arquitectura del Agente Operativo de Telegram

> **Ubicación del Módulo:** [`Telegram_Bot_Eidolon/`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Telegram_Bot_Eidolon/)  
> **Script Principal:** [`Telegram_Bot_Eidolon/bot_eidolon.py`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Telegram_Bot_Eidolon/bot_eidolon.py)  
> **Estado:** 100% Programado, Indexado y Listo para Conectar Token.

---

## 🚀 1. Prompt de Arranque para el Nuevo Chat

Cuando abras el nuevo chat dentro de este mismo proyecto, copia y pega este mensaje inicial para que el agente tome el mando de inmediato:

```text
Hola. Vamos a poner en marcha y gestionar el Agente de Telegram de Éidolon Lab que ya quedó construido en la carpeta `Telegram_Bot_Eidolon/` (documentado en `26_arquitectura_agente_telegram_eidolon.md` y en `00_INDICE_MAESTRO_EIDOLON.md`). Lee primero `Telegram_Bot_Eidolon/bot_eidolon.py` y `26_arquitectura_agente_telegram_eidolon.md` para sincronizar el estado actual y ayúdame a activarlo y probarlo.
```

---

## 🏗️ 2. Qué ya está construido y listo en `Telegram_Bot_Eidolon/`

El sistema fue diseñado para que Joche pueda controlar toda la operación editorial de **Lucas Koz (`@lucaskoz_`)**, **Verita (`@verita.ia`)**, **Emilia Paz (`@emiliapaz.zen`)** y **Éidolon Lab (`@eidolon.lab`)** desde un chat privado de Telegram en su teléfono móvil:

1. **Motor de Indexación Canónica (`EidolonAssetCatalog`):**
   * Escanea automáticamente todas las subcarpetas de `Avatares/`.
   * Excluye de raíz cualquier carpeta `_Archivadas*` o `Sin_Texto_Cruda` para garantizar que **jamás se envíe una imagen fuera de canon** (cero anillos en Verita, cero logos antiguos en Lucas).
   * Reconoce paquetes completos como las **9 láminas del Carrusel Mamba Mentality** de Lucas Koz y las envía en orden como álbum multimedia junto con su copy listo.

2. **Motor de Calendarios Sincronizados:**
   * Lee en tiempo real:
     * `00_CALENDARIO_MAESTRO_SEMANA_2.txt` (Plan recalibrado 4 al 12 de noviembre).
     * `00_CALENDARIO_STORIES_NOVIEMBRE_MOVIL.txt` (Las 94 stories del 5 al 30 de noviembre).
     * `00_CALENDARIO_FEED_NOVIEMBRE_MOVIL.txt` (Los 16 carruseles de segunda quincena + Reels).
   * Al pulsar **`📅 ¿Qué publico hoy?`**, **`🌅 ¿Qué toca mañana?`** o escribir `/dia <número>` (ej. `/dia 08`), devuelve el bloque exacto de publicaciones del día y genera **botones interactivos debajo del mensaje** para descargar cada imagen en alta calidad con un solo toque.

3. **Teclado Persistente de Cabina de Mando:**
   * Fila 1: `📅 ¿Qué publico hoy?` | `🌅 ¿Qué toca mañana?`
   * Fila 2: `🖤 Lucas Koz` | `🔹 Verita` | `🕯️ Emilia Paz`
   * Fila 3: `🎬 Guiones Reels` | `🔍 Buscar Imagen` | `🏛️ Éidolon Lab`

4. **Cerebro Conversacional con Gemini API (Opcional / Integrado):**
   * Si se agrega `GEMINI_API_KEY` en `Telegram_Bot_Eidolon/.env`, el bot responde a cualquier mensaje libre con la voz del **Arquitecto Lúcido**, redacta nuevos copies bajo las reglas de `AGENTS.md` y adjunta automáticamente cualquier foto del catálogo usando la etiqueta interna `[SEND_IMAGE: archivo.jpg]`.
   * Incluso sin `GEMINI_API_KEY`, todos los botones, calendarios, buscador de imágenes (`/foto <nombre>`) y envío de carruseles funcionan al 100%.

---

## 🔑 3. Pasos para Activarlo (En 2 Minutos)

1. **Crear el Bot en Telegram (`@BotFather`):**
   * En Telegram, busca el usuario oficial verificado **`@BotFather`**.
   * Envíale el comando `/newbot`.
   * Ponle un nombre (ej. `Éidolon Lab Director`) y un usuario terminado en `bot` (ej. `eidolon_lab_joche_bot`).
   * `@BotFather` te entregará un **Token HTTP API** (ejemplo: `7483920192:AAH...`).

2. **Pegar el Token en `.env`:**
   * Abre [`Telegram_Bot_Eidolon/.env`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Telegram_Bot_Eidolon/.env) (o dáselo al agente en el nuevo chat para que él lo escriba por ti).
   * Coloca el token en `TELEGRAM_BOT_TOKEN=...`.

3. **Encender el Bot:**
   * Ejecuta [`Telegram_Bot_Eidolon/iniciar_bot_telegram.bat`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Telegram_Bot_Eidolon/iniciar_bot_telegram.bat) o pídele al agente en el nuevo chat que lo inicie en segundo plano.
   * Abre tu bot en Telegram y envíale `/start`.

---

## 🛠️ 4. Expansiones Disponibles para el Nuevo Chat

En el nuevo chat puedes pedirle al agente cualquiera de estas mejoras sobre la base ya creada:
* **Recordatorios Automáticos (`JobQueue`):** Que el bot te mande un mensaje automático a tu celular a las `10:00 AM`, `01:30 PM`, `03:30 PM` y `06:00 PM` con la foto y el copy exacto que toca publicar en ese minuto.
* **Generación de Nuevas Imágenes desde Telegram:** Pedirle por Telegram una variante y que el agente la procese y te la devuelva al chat.
* **Despliegue en la Nube 24/7:** Subir `Telegram_Bot_Eidolon/` a Railway o Render conectado a Google Drive para que funcione incluso con la PC apagada.
