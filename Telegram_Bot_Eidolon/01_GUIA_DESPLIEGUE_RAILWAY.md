# ÉIDOLON LAB ∃ — Guía de Despliegue 24/7 en Railway

Todo el proyecto ya está preparado para ejecutarse en **Railway** en contenedores Linux con la hora oficial de Colombia (`America/Bogota`).

---

## 📦 Archivos de Nube Listos en la Raíz

* [`requirements.txt`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/requirements.txt) — Dependencias Python (`python-telegram-bot`, `python-dotenv`, `google-genai`, `tzdata`).
* [`Procfile`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Procfile) — Declara proceso tipo `worker` (sin puerto web HTTP).
* [`railway.json`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/railway.json) — Configura arranque y reinicio automático en caso de fallo.
* [`.gitignore`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/.gitignore) — Protege tu archivo `.env` (token privado), bloqueos, logs y carpetas `_Archivadas*`.

---

## 🚀 Pasos para Subir a Railway (5 Minutos)

1. **Crear un repositorio privado en GitHub:**
   * En GitHub crea un repositorio **Private** (ej. `eidolon-telegram-bot`).
   * Sube la carpeta raíz del proyecto (el `.gitignore` se encargará de excluir tu `.env` secreto).
2. **Conectar en Railway:**
   * Entra a [railway.app](https://railway.app) e inicia sesión con GitHub.
   * Haz clic en **New Project** $\rightarrow$ **Deploy from GitHub repo** $\rightarrow$ elige `eidolon-telegram-bot`.
3. **Configurar Variables de Entorno en Railway (*Variables*):**
   Agrega exactamente estas variables en la pestaña **Variables** del servicio:
   * `TELEGRAM_BOT_TOKEN` = *(el valor que tienes en tu archivo local `Telegram_Bot_Eidolon/.env`)*
   * `ALLOWED_USER_IDS` = `8720746502`
   * `REMINDER_MODE` = `matutino`
   * `MORNING_BRIEF_HOUR` = `8`
   * `REMINDER_CHECK_INTERVAL` = `600`
   * `BOT_TIMEZONE` = `America/Bogota`
   * *(Opcional)* `GEMINI_API_KEY` = tu clave si deseas respuestas conversacionales libres.
4. **Verificar Logs en Vivo:**
   * En la pestaña **Deploy Logs** deberás ver:  
     `Catálogo indexado: 226 imágenes canónicas listas.`  
     `Application started`

---

## ⚠️ Regla Crítica al Pasar a Railway (Cero Conflictos)

Telegram permite **una única sesión activa por Token** al mismo tiempo.  
Cuando Railway esté encendido en la nube:
1. Detén el bot en tu PC local (si está corriendo en segundo plano).
2. Ejecuta **[`quitar_autoarranque_windows.bat`](file:///c:/Users/Joche%20D/Magma/CLIENTES/VERITIA/PROYECTOS/AGENCIA%20INFLU%20IA/Telegram_Bot_Eidolon/quitar_autoarranque_windows.bat)** para que tu computador ya no intente encenderlo localmente al arrancar Windows y no choque con Railway (`409 Conflict`).
