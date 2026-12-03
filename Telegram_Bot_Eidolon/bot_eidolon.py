#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
========================================================================================
ÉIDOLON LAB ∃ — CABINA DE MANDO MÓVIL (TELEGRAM AGENT BOT)
========================================================================================
Rol: Director Operativo y Estratega de Contenido de Éidolon Lab (Arquetipo: Arquitecto Lúcido)
Sede: Medellín, Colombia | División de Talento Virtual de Veritia

Funciones principales:
1. Consulta de publicaciones del día (/hoy, /manana, /dia <DD>) en Feed, Stories y Reels.
2. Envío directo de imágenes canónicas (4:5 y 9:16) y carruseles completos al chat de Telegram.
3. Entrega de copies listos para copiar y pegar con un toque en formato monoespaciado/limpio.
4. Buscador inteligente de activos visuales por avatar (Lucas Koz, Verita, Emilia Paz, Éidolon).
5. Asistente conversacional conectado a Gemini API con memoria de los calendarios y canon.
========================================================================================
"""

import os
import json
import hashlib
import asyncio
import re
import sys
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

try:
    import msvcrt
except ImportError:
    msvcrt = None

try:
    import fcntl
except ImportError:
    fcntl = None

from dotenv import load_dotenv
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    InputMediaPhoto,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# Intentar importar el SDK oficial de Google GenAI para respuestas conversacionales inteligentes
try:
    from google import genai
    from google.genai import types as genai_types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

# Configurar salida UTF-8 en Windows
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Cargar variables de entorno (.env)
BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent
load_dotenv(BOT_DIR / ".env")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
ALLOWED_USER_IDS_RAW = os.getenv("ALLOWED_USER_IDS", "").strip()
ALLOWED_USER_IDS = {
    int(uid.strip())
    for uid in ALLOWED_USER_IDS_RAW.split(",")
    if uid.strip().isdigit()
}

VALID_REMINDER_MODES = ("matutino", "horario", "ambos", "apagado")
_raw_mode = os.getenv("REMINDER_MODE", "matutino").strip().lower()
REMINDER_MODE = _raw_mode if _raw_mode in VALID_REMINDER_MODES else "matutino"

try:
    MORNING_BRIEF_HOUR = max(0, min(23, int(os.getenv("MORNING_BRIEF_HOUR", "8").strip())))
except ValueError:
    MORNING_BRIEF_HOUR = 8

try:
    REMINDER_CHECK_INTERVAL = max(60, int(os.getenv("REMINDER_CHECK_INTERVAL", "600").strip()))
except ValueError:
    REMINDER_CHECK_INTERVAL = 600

BOT_TIMEZONE = os.getenv("BOT_TIMEZONE", "America/Bogota").strip() or "America/Bogota"
try:
    _LOCAL_TZ = ZoneInfo(BOT_TIMEZONE) if ZoneInfo is not None else timezone(timedelta(hours=-5))
except Exception:
    _LOCAL_TZ = timezone(timedelta(hours=-5))


def now_colombia() -> datetime:
    """Devuelve la fecha/hora actual en Colombia (UTC-5), incluso en servidores en UTC."""
    return datetime.now(_LOCAL_TZ).replace(tzinfo=None)


# Configuración de logs (consola + archivo rotativo para ejecución silenciosa en segundo plano)
_log_handlers: List[logging.Handler] = [logging.StreamHandler(sys.stdout)]
try:
    _log_handlers.append(
        RotatingFileHandler(BOT_DIR / "bot_eidolon.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    )
except Exception:
    pass

logging.basicConfig(
    format="%(asctime)s - [ÉIDOLON BOT] - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=_log_handlers,
)
logger = logging.getLogger(__name__)

# Rutas maestras del proyecto
AVATARES_DIR = PROJECT_ROOT / "Avatares"
CALENDARIO_SEMANA2_TXT = PROJECT_ROOT / "00_CALENDARIO_MAESTRO_SEMANA_2.txt"
CALENDARIO_STORIES_TXT = PROJECT_ROOT / "00_CALENDARIO_STORIES_NOVIEMBRE_MOVIL.txt"
CALENDARIO_FEED_TXT = PROJECT_ROOT / "00_CALENDARIO_FEED_NOVIEMBRE_MOVIL.txt"
ESTRATEGIA_MES_MD = PROJECT_ROOT / "20_estrategia_redes_noviembre_resto_mes.md"
REELS_VERITA_MD = PROJECT_ROOT / "24_plan_maestro_reels_verita_noviembre.md"
REELS_EMILIA_MD = PROJECT_ROOT / "25_plan_maestro_reels_emilia_paz_noviembre.md"
REELS_LUCAS_TXT = AVATARES_DIR / "Lucas_Unicornio" / "00_GUIONES_Y_PROMPTS_VIDEOS_BLACK_FRIDAY.txt"

# ========================================================================================
# 1. MOTOR DE INDEXACIÓN DE ACTIVOS CANÓNICOS (CERO ARCHIVOS DESCARTADOS)
# ========================================================================================

class EidolonAssetCatalog:
    """Indexa todas las imágenes aprobadas y canónicas del proyecto excluyendo carpetas _Archivadas."""

    ACTIVE_AVATARS = ("lucas", "verita", "emilia", "eidolon")

    def __init__(self, root_dir: Path):
        self.root_dir = root_dir
        self.avatares_dir = root_dir / "Avatares"
        self.images_by_name: Dict[str, Path] = {}
        self.images_by_relpath: Dict[str, Path] = {}
        self.images_by_token: Dict[str, Path] = {}
        self.images_by_avatar: Dict[str, List[Path]] = {
            "lucas": [],
            "verita": [],
            "emilia": [],
            "eidolon": [],
        }
        self.refresh_index()

    def token_for(self, path: Path) -> str:
        rel = path.relative_to(self.root_dir).as_posix().lower()
        return hashlib.md5(rel.encode("utf-8")).hexdigest()[:12]

    @staticmethod
    def _normalize_avatar_hint(avatar_hint: Optional[str]) -> Optional[str]:
        if not avatar_hint:
            return None
        low = avatar_hint.lower()
        if "lucas" in low or "unicornio" in low:
            return "lucas"
        if "verita" in low:
            return "verita"
        if "emilia" in low or "amalia" in low:
            return "emilia"
        if "eidolon" in low:
            return "eidolon"
        return None

    def refresh_index(self) -> int:
        self.images_by_name.clear()
        self.images_by_relpath.clear()
        self.images_by_token.clear()
        for k in self.images_by_avatar:
            self.images_by_avatar[k].clear()

        if not self.avatares_dir.exists():
            logger.warning(f"No se encontró el directorio de Avatares: {self.avatares_dir}")
            return 0

        reserve_names: Dict[str, Path] = {}
        for root, dirs, files in os.walk(self.avatares_dir):
            # Filtrar carpetas fuera de canon o archivadas
            dirs[:] = [
                d for d in dirs
                if not d.startswith("_Archivadas")
                and not d.startswith(".")
                and "Sin_Texto_Cruda" not in d
            ]
            root_path = Path(root)
            rel_folder = root_path.relative_to(self.root_dir).as_posix().lower()

            avatar_key = None
            if "/lucas_unicornio" in f"/{rel_folder}":
                avatar_key = "lucas"
            elif "/verita" in f"/{rel_folder}":
                avatar_key = "verita"
            elif "/emilia_velas" in f"/{rel_folder}":
                avatar_key = "emilia"
            elif "/eidolon_lab" in f"/{rel_folder}":
                avatar_key = "eidolon"

            for f in sorted(files):
                if f.lower().endswith((".jpg", ".jpeg", ".png")):
                    full_path = root_path / f
                    rel_from_root = full_path.relative_to(self.root_dir).as_posix().lower()
                    rel_from_avatares = full_path.relative_to(self.avatares_dir).as_posix().lower()
                    self.images_by_relpath[rel_from_root] = full_path
                    self.images_by_relpath[rel_from_avatares] = full_path
                    self.images_by_token[self.token_for(full_path)] = full_path
                    if avatar_key:
                        self.images_by_avatar[avatar_key].append(full_path)
                        # Los avatares activos tienen prioridad ante nombres repetidos
                        if f.lower() not in self.images_by_name:
                            self.images_by_name[f.lower()] = full_path
                    else:
                        reserve_names.setdefault(f.lower(), full_path)

        # Rellenar nombres que solo existan en carpetas de reserva sin sobreescribir activos
        for name_k, p in reserve_names.items():
            self.images_by_name.setdefault(name_k, p)

        total = len(self.images_by_relpath) // 2
        logger.info(f"Catálogo indexado: {total} imágenes canónicas listas.")
        return total

    def find_image(self, query: str, avatar_hint: Optional[str] = None) -> Optional[Path]:
        """Busca una imagen priorizando ruta relativa exacta, hint de avatar y coincidencia parcial."""
        raw_norm = query.strip().replace("\\", "/").lower().lstrip("./")
        if not raw_norm:
            return None

        # 1. Coincidencia exacta por ruta relativa solo cuando la consulta incluye carpeta
        if "/" in raw_norm:
            if raw_norm in self.images_by_relpath:
                return self.images_by_relpath[raw_norm]

            for rel_k, path in self.images_by_relpath.items():
                if rel_k.endswith("/" + raw_norm):
                    return path

        clean_q = Path(raw_norm).name.lower()
        hint_key = self._normalize_avatar_hint(avatar_hint)

        # 2. Nombre exacto dentro del avatar sugerido (evita colisiones tipo 05_hablando_camara.jpg)
        if hint_key:
            for p in self.images_by_avatar.get(hint_key, []):
                if p.name.lower() == clean_q:
                    return p

        # 3. Nombre exacto global (con prioridad de avatares activos)
        if clean_q in self.images_by_name:
            return self.images_by_name[clean_q]

        # 4. Búsqueda parcial por tokens (priorizando avatar_hint si existe)
        tokens = [t for t in re.split(r"[\s_/\\.-]+", raw_norm) if len(t) > 2]
        if not tokens:
            return None

        candidate_paths = self.images_by_avatar.get(hint_key, []) if hint_key else list(self.images_by_name.values())
        if hint_key and not candidate_paths:
            candidate_paths = list(self.images_by_name.values())

        best_match = None
        best_score = 0
        for path in candidate_paths:
            rel_s = path.relative_to(self.avatares_dir).as_posix().lower()
            score = sum(1 for t in tokens if t in rel_s)
            if score > best_score:
                best_score = score
                best_match = path
        if best_match and best_score > 0:
            return best_match

        if hint_key:
            return self.find_image(query, avatar_hint=None)
        return None

    def find_multiple_images(self, text_block: str, avatar_hint: Optional[str] = None) -> List[Path]:
        """Extrae todos los archivos .jpg/.png mencionados en un bloque conservando rutas y orden."""
        found: List[Path] = []
        seen = set()

        # 1. Caso especial: Carrusel Mamba Mentality de Lucas (9 láminas)
        if "carrusel_01_mamba_mentality_lifestyle" in text_block.lower():
            mamba_dir = self.avatares_dir / "Lucas_Unicornio" / "Carrusel_01_Mamba_Mentality_Lifestyle"
            canonical_mamba = [
                "01_slide_portada_gym_moderno.jpg",
                "02_slide_kobe_descansa_al_final.jpg",
                "03_slide_manos_tiza_hierro.jpg",
                "04_slide_kobe_obsesion_24.jpg",
                "05_slide_libreta_bocetos_tachos.jpg",
                "06_slide_nota_reglas_unicornio.jpg",
                "07_slide_cafe_manana_laureles.jpg",
                "08_slide_kobe_mirada_enfoque.jpg",
                "09_slide_cierre_terraza_provenza_biblia.jpg",
            ]
            for fname in canonical_mamba:
                p = mamba_dir / fname
                if p.exists() and p not in seen:
                    found.append(p)
                    seen.add(p)

        # 2. Buscar patrones de archivos .jpg / .png explícitos (soporta rutas completas Avatares/...)
        matches = re.findall(r"([a-zA-Z0-9_./\\-]+\.(?:jpg|jpeg|png))", text_block, flags=re.IGNORECASE)
        for m in matches:
            img_path = self.find_image(m.strip("./\\"), avatar_hint=avatar_hint)
            if img_path and img_path not in seen:
                found.append(img_path)
                seen.add(img_path)

        return found


CATALOG = EidolonAssetCatalog(PROJECT_ROOT)


# ========================================================================================
# 2. MOTOR DE LECTURA DE CALENDARIOS Y COPIES
# ========================================================================================

def read_text_safe(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        logger.error(f"Error leyendo {path}: {e}")
        return ""


def extract_day_schedule(day_num: int, month_str: str = "NOV") -> Dict[str, str]:
    """
    Busca toda la programación de un día específico (ej. día 6 de Noviembre)
    combinando:
    - 00_CALENDARIO_MAESTRO_SEMANA_2.txt
    - 00_CALENDARIO_STORIES_NOVIEMBRE_MOVIL.txt
    - 00_CALENDARIO_FEED_NOVIEMBRE_MOVIL.txt
    """
    results = {
        "semana2": "",
        "stories_mes": "",
        "feed_mes": "",
    }

    # 1. Buscar en 00_CALENDARIO_MAESTRO_SEMANA_2.txt (ej. "📅 VIERNES 6 NOV 2026")
    t_sem2 = read_text_safe(CALENDARIO_SEMANA2_TXT)
    if t_sem2:
        pattern_sem2 = rf"(📅\s+[A-ZÁÉÍÓÚÑ]+\s+0?{day_num}\s+{month_str}\s+2026.*?)(?=\n-+\n📅|\Z)"
        m = re.search(pattern_sem2, t_sem2, flags=re.IGNORECASE | re.DOTALL)
        if m:
            results["semana2"] = m.group(1).strip()

    # 2. Buscar en 00_CALENDARIO_STORIES_NOVIEMBRE_MOVIL.txt (ej. "📅 LUNES 09 Nov 2026")
    t_stories = read_text_safe(CALENDARIO_STORIES_TXT)
    if t_stories:
        pattern_st = rf"(📅\s+[A-ZÁÉÍÓÚÑ]+\s+0?{day_num}\s+{month_str}\s+2026.*?)(?=\n-+\n📅|\Z)"
        m = re.search(pattern_st, t_stories, flags=re.IGNORECASE | re.DOTALL)
        if m:
            results["stories_mes"] = m.group(1).strip()

    # 3. Buscar en 00_CALENDARIO_FEED_NOVIEMBRE_MOVIL.txt (ej. "📅 MARTES 17 NOV 2026")
    t_feed = read_text_safe(CALENDARIO_FEED_TXT)
    if t_feed:
        pattern_fd = rf"(📅\s+[A-ZÁÉÍÓÚÑ]+\s+0?{day_num}\s+{month_str}\s+2026.*?)(?=\n-+\n📅|\Z)"
        matches = re.findall(pattern_fd, t_feed, flags=re.IGNORECASE | re.DOTALL)
        if matches:
            results["feed_mes"] = "\n\n".join(m.strip() for m in matches)

    return results


# ========================================================================================
# 3. TECLADO PRINCIPAL Y SEGURIDAD
# ========================================================================================

MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        ["📅 ¿Qué publico hoy?", "🌅 ¿Qué toca mañana?"],
        ["🔔 Recordatorios", "⏰ Próxima Publicación"],
        ["🖤 Lucas Koz", "🔹 Verita", "🕯️ Emilia Paz"],
        ["🎬 Guiones Reels", "🔍 Buscar Imagen", "🏛️ Éidolon Lab"],
    ],
    resize_keyboard=True,
    is_persistent=True,
)


def is_authorized(user_id: int) -> bool:
    """Verifica si el usuario de Telegram tiene permiso para operar el bot."""
    if not ALLOWED_USER_IDS:
        # Si aún no se ha configurado ALLOWED_USER_IDS en .env, permite el uso e imprime el ID en consola
        logger.info(f"Acceso recibido de User ID: {user_id}. (Configura ALLOWED_USER_IDS={user_id} en .env)")
        return True
    return user_id in ALLOWED_USER_IDS


# ========================================================================================
# 4. HANDLERS DE COMANDOS Y BOTONES
# ========================================================================================

MONTH_ES_ABBR = {
    1: "ENE", 2: "FEB", 3: "MAR", 4: "ABR", 5: "MAY", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SEP", 10: "OCT", 11: "NOV", 12: "DIC",
}


def get_month_abbr(dt: Optional[datetime] = None) -> str:
    ref = dt or now_colombia()
    return MONTH_ES_ABBR.get(ref.month, "NOV")


def split_text_blocks_safe(text: str, max_len: int = 3300) -> List[str]:
    """Divide texto extenso respetando saltos de párrafo para no romper bloques ``` de Telegram."""
    paragraphs = text.split("\n\n")
    chunks: List[str] = []
    cur = ""
    for para in paragraphs:
        candidate = f"{cur}\n\n{para}" if cur else para
        if len(candidate) <= max_len:
            cur = candidate
        else:
            if cur:
                chunks.append(cur)
                cur = ""
            if len(para) <= max_len:
                cur = para
            else:
                for i in range(0, len(para), max_len):
                    chunks.append(para[i:i + max_len])
    if cur:
        chunks.append(cur)
    return chunks or [text[:max_len]]


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not is_authorized(user.id):
        await update.message.reply_text("⛔ Acceso restringido. Este sistema pertenece a Éidolon Lab.")
        return

    CATALOG.refresh_index()
    first_name_clean = (user.first_name or "Director").replace("*", "").replace("_", "")
    welcome_msg = (
        f"🏛️ *ÉIDOLON LAB ∃ — Cabina de Mando Activa*\n\n"
        f"Bienvenido, *{first_name_clean}* (`ID: {user.id}`).\n"
        f"Cronograma unificado (SSOT) sincronizado con Drive y cero piezas repetidas.\n\n"
        f"📊 *Estado del Catálogo Local/Drive:*\n"
        f"• Total piezas canónicas indexadas: `{len(CATALOG.images_by_token)}`\n"
        f"• Lucas Koz (@lucaskoz_): `{len(CATALOG.images_by_avatar['lucas'])}` archivos\n"
        f"• Verita (@verita.ia): `{len(CATALOG.images_by_avatar['verita'])}` archivos\n"
        f"• Emilia Paz (@emiliapaz.zen): `{len(CATALOG.images_by_avatar['emilia'])}` archivos\n\n"
        f"⚡ *Comandos Rápidos:*\n"
        f"• `/hoy` — Ver todo lo que corresponde publicar hoy y descargar sus fotos.\n"
        f"• `/manana` — Ver el cronograma de mañana.\n"
        f"• `/dia 07` — Consultar cualquier día de diciembre (del 03 al 17).\n"
        f"• `/recordatorios` y `/proximo` — Ver estado de alertas automáticas.\n"
        f"• `/alertas <matutino|horario|ambos|apagado>` — Cambiar o pausar recordatorios.\n"
        f"• `/foto <nombre>` — Recibir cualquier imagen en alta calidad.\n"
        f"• O simplemente pulsa los botones del teclado inferior."
    )
    try:
        await update.message.reply_text(
            welcome_msg,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=MAIN_KEYBOARD,
        )
    except Exception as e:
        logger.warning(f"Error enviando welcome_msg con markdown: {e}")
        await update.message.reply_text(
            welcome_msg.replace("*", "").replace("`", ""),
            reply_markup=MAIN_KEYBOARD,
        )


async def send_day_plan(update: Update, day_num: int, label: str, month_str: Optional[str] = None) -> None:
    """Envía el resumen completo del día solicitado junto con botones exactos para descargar fotos."""
    m_code = month_str or get_month_abbr()
    schedule = extract_day_schedule(day_num, m_code)

    primary_text = schedule["semana2"]
    if primary_text:
        header_label = f"📌 *PLAN MAESTRO UNIFICADO — {label} ({day_num:02d} {m_code} 2026):*"
        source_blocks = [primary_text]
        raw_all = primary_text
    else:
        fallback_parts = []
        if schedule["stories_mes"]:
            fallback_parts.append(schedule["stories_mes"])
        if schedule["feed_mes"]:
            fallback_parts.append(schedule["feed_mes"])
        if not fallback_parts:
            await update.effective_message.reply_text(
                f"No encontré programación específica registrada para el día *{day_num:02d} {m_code}*.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=MAIN_KEYBOARD,
            )
            return
        header_label = f"📌 *PROGRAMACIÓN — {label} ({day_num:02d} {m_code} 2026):*"
        source_blocks = fallback_parts
        raw_all = "\n".join(fallback_parts)

    day_images = CATALOG.find_multiple_images(raw_all)

    buttons = [
        [InlineKeyboardButton(f"📥 Recibir todas las fotos del día {day_num:02d} ({len(day_images)})", callback_data=f"send_day_imgs:{m_code}:{day_num}")]
    ] if day_images else []

    if m_code == "NOV" and day_num == 24:
        buttons.insert(0, [InlineKeyboardButton("🕯️ Ver Mañana Mié 25 (Estreno Emilia & Carruseles)", callback_data="view_day:NOV:25")])

    # Botones individuales usando token único (evita colisiones tipo 05_hablando_camara.jpg y límite de 64B)
    for img in day_images[:20]:
        short_name = f"{img.parent.name[:10]}/{img.name[:24]}"
        buttons.append([InlineKeyboardButton(f"🖼️ {short_name}", callback_data=f"imgt:{CATALOG.token_for(img)}")])

    reply_markup = InlineKeyboardMarkup(buttons) if buttons else None

    safe_parts: List[str] = []
    for block in source_blocks:
        for seg in split_text_blocks_safe(block, max_len=3300):
            safe_parts.append(seg)

    for idx, seg in enumerate(safe_parts):
        is_last = idx == len(safe_parts) - 1
        prefix = f"{header_label}\n" if idx == 0 else f"📌 *(Cont. {day_num:02d} {m_code} — parte {idx + 1}/{len(safe_parts)}):*\n"
        clean_seg = seg.replace("```", "'''")
        payload = f"{prefix}```\n{clean_seg}\n```"
        try:
            await update.effective_message.reply_text(
                payload,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup if is_last else None,
            )
        except Exception as e:
            logger.warning(f"Fallback texto plano en send_day_plan: {e}")
            await update.effective_message.reply_text(
                f"{prefix.replace('*', '')}\n{seg}",
                reply_markup=reply_markup if is_last else None,
            )


async def hoy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    now = now_colombia()
    await send_day_plan(update, now.day, "HOY", get_month_abbr(now))


async def manana_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    tmr = now_colombia() + timedelta(days=1)
    await send_day_plan(update, tmr.day, "MAÑANA", get_month_abbr(tmr))


async def dia_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Uso: `/dia <número>` (ejemplo: `/dia 13` o `/dia 27`)", parse_mode=ParseMode.MARKDOWN)
        return
    day_num = int(context.args[0])
    await send_day_plan(update, day_num, f"DÍA {day_num:02d}", get_month_abbr())


async def foto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Busca y envía una foto por nombre o palabra clave."""
    if not is_authorized(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text(
            "Indica el nombre o palabra clave de la imagen.\nEjemplo: `/foto gancho` o `/foto verita_y_joche`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    query = " ".join(context.args)
    img_path = CATALOG.find_image(query)
    if not img_path or not img_path.exists():
        await update.message.reply_text(f"⚠️ No encontré ninguna imagen canónica que coincida con: `{query}`", parse_mode=ParseMode.MARKDOWN)
        return

    await send_single_image(update, img_path)


async def send_single_image(update: Update, img_path: Path, custom_caption: str = "") -> None:
    """Envía una imagen al chat de Telegram indicando su ruta y nombre de archivo."""
    caption = custom_caption or f"🖼️ *{img_path.name}*\n📁 `{img_path.parent.name}/{img_path.name}`"
    try:
        with open(img_path, "rb") as f:
            await update.effective_message.reply_photo(
                photo=f,
                caption=caption[:1024],
                parse_mode=ParseMode.MARKDOWN,
            )
    except Exception as e:
        logger.error(f"Error enviando imagen {img_path}: {e}")
        await update.effective_message.reply_text(f"❌ Error al enviar `{img_path.name}`: {e}", parse_mode=ParseMode.MARKDOWN)


async def show_avatar_menu(update: Update, avatar_key: str, title: str, copy_file: Path) -> None:
    """Muestra los archivos y botones de descarga rápida de un avatar específico."""
    imgs = CATALOG.images_by_avatar.get(avatar_key, [])
    buttons = []
    for img in imgs[:12]:
        buttons.append([InlineKeyboardButton(f"🖼️ {img.name[:38]}", callback_data=f"imgt:{CATALOG.token_for(img)}")])

    if copy_file.exists():
        buttons.insert(0, [InlineKeyboardButton("📋 Ver Archivo de Copies / Calendario", callback_data=f"txt:{avatar_key}")])

    if avatar_key == "lucas":
        buttons.insert(0, [InlineKeyboardButton("🐍 Referencia Histórica: Mamba Mentality (Ya publicado)", callback_data="pack:mamba")])

    msg = (
        f"*{title}*\n"
        f"Activos canónicos disponibles: `{len(imgs)}` imágenes.\n"
        f"Selecciona una pieza abajo para recibirla al instante o escríbeme qué necesitas:"
    )
    await update.effective_message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Maneja los toques en botones Inline (descarga de fotos, carruseles y textos)."""
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("imgt:"):
        tok = data.split(":", 1)[1]
        img_path = CATALOG.images_by_token.get(tok)
        if img_path and img_path.exists():
            await send_single_image(update, img_path)
        else:
            await query.message.reply_text("⚠️ Archivo no encontrado en catálogo.")

    elif data.startswith("img:"):
        fname = data.split(":", 1)[1]
        img_path = CATALOG.find_image(fname)
        if img_path and img_path.exists():
            await send_single_image(update, img_path)
        else:
            await query.message.reply_text(f"⚠️ Archivo no encontrado: `{fname}`", parse_mode=ParseMode.MARKDOWN)

    elif data == "pack:mamba":
        await query.message.reply_text("⏳ Enviando las 9 láminas históricas del Carrusel *Mamba Mentality* (Nota: ya publicado el 05 Nov)...", parse_mode=ParseMode.MARKDOWN)
        mamba_imgs = CATALOG.find_multiple_images("carrusel_01_mamba_mentality_lifestyle", avatar_hint="lucas")
        media_group = []
        files_to_close = []
        try:
            for idx, p in enumerate(mamba_imgs, 1):
                f = open(p, "rb")
                files_to_close.append(f)
                cap = f"Lámina {idx}/9 — {p.name}" if idx == 1 else ""
                media_group.append(InputMediaPhoto(media=f, caption=cap))
            if media_group:
                await query.message.reply_media_group(media=media_group)
        finally:
            for f in files_to_close:
                f.close()

        copy_mamba = (
            "Últimamente me preguntan mucho cómo mantener el enfoque cuando todo afuera es ruido y prisa.\n\n"
            "La respuesta corta: dejar de negociar contigo mismo.\n\n"
            "Kobe lo llamaba Mamba Mentality. No tiene que ver solo con baloncesto; tiene que ver con cómo haces cualquier cosa cuando nadie te está mirando. Cómo entrenas a primera hora en Medellín, cómo cuidas cada milímetro en tu mesa de trabajo y cómo sostienes tu estándar cuando sería más fácil hacer las cosas a medias.\n\n"
            "Descansa al final, no en el medio.\n\n"
            "Cero atajos en el hierro. Cero atajos en el oficio.\n\n"
            "Guarda esto si estás cerrando el año enfocado en construir lo tuyo. 🖤🐍\n\n"
            "#LucasKoz #UnicornioTaller #MambaMentality #MedellinStreetwear #Disciplina #ElPoblado"
        )
        await query.message.reply_text(f"📋 *Copy histórico de Mamba Mentality:*\n```\n{copy_mamba}\n```", parse_mode=ParseMode.MARKDOWN)

    elif data.startswith("view_day:"):
        parts = data.split(":")
        m_code, d_num = parts[1], int(parts[2])
        await send_day_plan(update, d_num, f"DÍA {d_num:02d}", m_code)

    elif data.startswith("send_day_imgs:"):
        parts = data.split(":")
        if len(parts) == 3:
            m_code, day_num = parts[1], int(parts[2])
        else:
            m_code, day_num = get_month_abbr(), int(parts[1])
        schedule = extract_day_schedule(day_num, m_code)
        raw_all = schedule["semana2"] or f"{schedule['stories_mes']}\n{schedule['feed_mes']}"
        day_imgs = CATALOG.find_multiple_images(raw_all)
        if not day_imgs:
            await query.message.reply_text("No se detectaron imágenes adjuntas para ese día.")
            return
        await query.message.reply_text(f"📤 Enviando *{len(day_imgs)}* imágenes únicas del día {day_num:02d} {m_code}...", parse_mode=ParseMode.MARKDOWN)
        for p in day_imgs:
            await send_single_image(update, p)

    elif data.startswith("txt:"):
        av = data.split(":", 1)[1]
        file_map = {
            "lucas": AVATARES_DIR / "Lucas_Unicornio" / "00_CALENDARIO_Y_COPIES_LUCAS.txt",
            "verita": AVATARES_DIR / "Verita" / "00_CALENDARIO_Y_COPIES_VERITA.txt",
            "emilia": AVATARES_DIR / "Emilia_Velas" / "00_CALENDARIO_Y_COPIES_EMILIA.txt",
            "eidolon": AVATARES_DIR / "Eidolon_Lab" / "00_LEEME_COPIES_Y_GUIA_REDES.txt",
        }
        target_f = file_map.get(av)
        if target_f and target_f.exists():
            txt = read_text_safe(target_f)
            await query.message.reply_text(f"📄 *Extracto de {target_f.name}:*\n```\n{txt[:3500]}\n```", parse_mode=ParseMode.MARKDOWN)




# ========================================================================================
# 4.5. SISTEMA PROACTIVO DE RECORDATORIOS AUTOMATIZADOS (PUSH NOTIFICATIONS)
# ========================================================================================

class PublicationEvent:
    def __init__(
        self,
        time_str: str,
        hour: int,
        minute: int,
        header: str,
        account: str,
        channel: str,
        fmt: str,
        files: List[str],
        copy_in: str,
        copy_out: str,
        objective: str,
        stickers: str,
    ):
        self.time_str = time_str
        self.hour = hour
        self.minute = minute
        self.header = header
        self.account = account
        self.channel = channel
        self.format = fmt
        self.files = files
        self.copy_in = copy_in
        self.copy_out = copy_out
        self.objective = objective
        self.stickers = stickers

    def to_summary(self) -> str:
        return f"{self.time_str} | {self.account} ({self.channel} - {self.format})"


NOTIFIED_FILE = BOT_DIR / ".notified_events.json"


def load_notified_events() -> set:
    if NOTIFIED_FILE.exists():
        try:
            data = json.loads(NOTIFIED_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return set(data)
        except Exception as e:
            logger.warning(f"No se pudo leer {NOTIFIED_FILE.name}: {e}")
    return set()


def save_notified_events() -> None:
    try:
        NOTIFIED_FILE.write_text(
            json.dumps(sorted(NOTIFIED_EVENTS), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e:
        logger.warning(f"No se pudo guardar {NOTIFIED_FILE.name}: {e}")


NOTIFIED_EVENTS: set = load_notified_events()
REMINDERS_ENABLED: bool = REMINDER_MODE != "apagado"


def parse_event_block(block: str) -> Optional[PublicationEvent]:
    lines = [l.rstrip() for l in block.strip().split("\n")]
    if not lines:
        return None
    header = lines[0].strip()
    time_m = re.search(r"\((\d{1,2}:\d{2}\s*(?:AM|PM))\)", header, re.IGNORECASE)
    if not time_m:
        return None
    time_str = time_m.group(1).strip()
    try:
        dt = datetime.strptime(time_str, "%I:%M %p")
        hour = dt.hour
        minute = dt.minute
    except Exception:
        return None

    account_m = re.search(r"@([a-zA-Z0-9_\.]+)", header)
    account = f"@{account_m.group(1)}" if account_m else "@eidolon.lab"

    channel = "Feed"
    if "Stories" in header:
        channel = "Stories"
    elif "Reel" in header or "TikTok" in header:
        channel = "Reels / Video"

    fmt = ""
    files: List[str] = []
    copy_in_parts: List[str] = []
    copy_out_parts: List[str] = []
    objective = ""
    stickers = ""
    current_field: Optional[str] = None

    for raw_l in lines[1:]:
        l = raw_l.strip()
        if re.match(r"^•\s*Formato\s*:", l):
            fmt = l.split(":", 1)[1].strip()
            current_field = "fmt"
        elif re.match(r"^•\s*Archivo\s*:", l):
            raw_files = l.split(":", 1)[1].strip()
            for item in re.split(r"\+|\,", raw_files):
                clean_f = item.strip()
                if clean_f:
                    files.append(clean_f)
            current_field = "files"
        elif re.match(r"^•\s*Copy IN\s*:", l):
            copy_in_parts = [l.split(":", 1)[1].strip()]
            current_field = "copy_in"
        elif re.match(r"^•\s*Copy OUT\s*:", l):
            copy_out_parts = [l.split(":", 1)[1].strip()]
            current_field = "copy_out"
        elif re.match(r"^•\s*Objetivo\s*:", l):
            objective = l.split(":", 1)[1].strip()
            current_field = "objective"
        elif re.match(r"^•\s*Sticker\s*:", l):
            stickers = l.split(":", 1)[1].strip()
            current_field = "stickers"
        elif re.match(r"^•\s*Vínculo\s*:", l):
            vinculo = l.split(":", 1)[1].strip()
            if vinculo and vinculo != "-":
                stickers = f"{stickers} | Vínculo: {vinculo}" if stickers else f"Vínculo: {vinculo}"
            current_field = "stickers"
        elif current_field == "copy_in":
            copy_in_parts.append(raw_l.strip())
        elif current_field == "copy_out":
            copy_out_parts.append(raw_l.strip())

    copy_in = "\n".join(copy_in_parts).strip()
    copy_out = "\n".join(copy_out_parts).strip()

    return PublicationEvent(
        time_str=time_str,
        hour=hour,
        minute=minute,
        header=header,
        account=account,
        channel=channel,
        fmt=fmt,
        files=files,
        copy_in=copy_in,
        copy_out=copy_out,
        objective=objective,
        stickers=stickers,
    )


def get_day_events(day_num: int, month_str: Optional[str] = None) -> List[PublicationEvent]:
    m_code = month_str or get_month_abbr()
    schedule = extract_day_schedule(day_num, m_code)
    raw = schedule.get("semana2", "")
    if not raw:
        return []
    blocks = re.split(r"\n(?=\[[^\]]+\]\s*—)", raw)
    events = []
    for b in blocks:
        ev = parse_event_block(b)
        if ev:
            events.append(ev)
    events.sort(key=lambda x: (x.hour, x.minute))
    return events


async def dispatch_single_event(bot, uid: int, ev: PublicationEvent) -> None:
    """Envía un recordatorio completo con alerta, imágenes y copy exacto listo para copiar."""
    alert_msg = (
        f"🚨 *[RECORDATORIO PROACTIVO — ÉIDOLON LAB]*\n"
        f"⏰ *Hora de Publicar:* `{ev.time_str}`\n"
        f"👤 *Cuenta:* `{ev.account}`\n"
        f"📌 *Canal:* `{ev.channel}`\n"
        f"🎯 *Formato:* {ev.format}\n"
    )
    if ev.objective:
        alert_msg += f"💡 *Objetivo:* {ev.objective}\n"
    if ev.stickers:
        alert_msg += f"🔘 *Sticker / CTA:* {ev.stickers}\n"

    await bot.send_message(chat_id=uid, text=alert_msg, parse_mode=ParseMode.MARKDOWN)

    imgs = CATALOG.find_multiple_images(" ".join(ev.files), avatar_hint=ev.account)
    if len(imgs) == 1:
        with open(imgs[0], "rb") as f:
            await bot.send_photo(chat_id=uid, photo=f, caption=f"📸 {imgs[0].name}")
    elif len(imgs) > 1:
        media_group = []
        files_to_close = []
        try:
            for idx, p in enumerate(imgs[:10], start=1):
                f = open(p, "rb")
                files_to_close.append(f)
                cap = f"Lámina {idx}/{len(imgs)} — {p.name}" if idx == 1 else ""
                media_group.append(InputMediaPhoto(media=f, caption=cap))
            if media_group:
                await bot.send_media_group(chat_id=uid, media=media_group)
        finally:
            for f in files_to_close:
                f.close()

    if ev.channel == "Stories" and ev.copy_in:
        await bot.send_message(
            chat_id=uid,
            text=f"📋 *Copy en pantalla para la Story (toca para copiar):*\n```\n{ev.copy_in}\n```",
            parse_mode=ParseMode.MARKDOWN,
        )
    elif ev.copy_out:
        for seg in split_text_blocks_safe(ev.copy_out, max_len=3300):
            await bot.send_message(
                chat_id=uid,
                text=f"📋 *Caption listo para copiar (toca el bloque):*\n```\n{seg.replace('```', '')}\n```",
                parse_mode=ParseMode.MARKDOWN,
            )
    elif ev.copy_in:
        await bot.send_message(
            chat_id=uid,
            text=f"📋 *Copy en pantalla:*\n```\n{ev.copy_in}\n```",
            parse_mode=ParseMode.MARKDOWN,
        )


async def send_morning_brief(bot, uid: int, day_num: int, month_str: str, events: List[PublicationEvent]) -> None:
    """Envía un único resumen matutino con toda la agenda del día y botones de descarga."""
    header = f"🌅 *RESUMEN MATUTINO — ÉIDOLON LAB ({day_num:02d} {month_str} 2026)*\n\n"
    lines = []
    all_files: List[str] = []
    for ev in events:
        lines.append(f"• `{ev.time_str}` — *{ev.account}* ({ev.channel})\n  {ev.format}")
        all_files.extend(ev.files)

    body = header + "\n".join(lines) + "\n\n💡 _Usa `/hoy` para ver los copies completos o toca abajo para descargar las imágenes._"
    day_images = CATALOG.find_multiple_images(" ".join(all_files))
    buttons = (
        [[InlineKeyboardButton(f"📥 Recibir todas las fotos del día {day_num:02d} ({len(day_images)})", callback_data=f"send_day_imgs:{month_str}:{day_num}")]]
        if day_images
        else []
    )
    reply_markup = InlineKeyboardMarkup(buttons) if buttons else None

    chunks = split_text_blocks_safe(body, max_len=3500)
    for idx, chunk in enumerate(chunks):
        markup = reply_markup if idx == len(chunks) - 1 else None
        try:
            await bot.send_message(chat_id=uid, text=chunk, parse_mode=ParseMode.MARKDOWN, reply_markup=markup)
        except Exception:
            await bot.send_message(chat_id=uid, text=chunk.replace("*", "").replace("`", ""), reply_markup=markup)


async def reminder_daemon(app: Application) -> None:
    """Bucle ligero en segundo plano que revisa el reloj cada N segundos (por defecto 10 min)."""
    interval_min = REMINDER_CHECK_INTERVAL // 60
    logger.info(
        f"Motor de recordatorios iniciado (modo: '{REMINDER_MODE}', "
        f"revisión cada {interval_min} min, hora matutina: {MORNING_BRIEF_HOUR:02d}:00)."
    )
    await asyncio.sleep(5)
    while True:
        try:
            if REMINDERS_ENABLED and REMINDER_MODE != "apagado" and ALLOWED_USER_IDS:
                now = now_colombia()
                m_code = get_month_abbr(now)
                today_events = get_day_events(now.day, m_code)

                # 1. Recordatorio único al inicio del día (ventana matutina: MORNING_BRIEF_HOUR a 13:59)
                if REMINDER_MODE in ("matutino", "ambos") and MORNING_BRIEF_HOUR <= now.hour < 14 and today_events:
                    morning_key = f"{now.strftime('%Y-%m-%d')}_RESUMEN_MATUTINO"
                    if morning_key not in NOTIFIED_EVENTS:
                        NOTIFIED_EVENTS.add(morning_key)
                        save_notified_events()
                        logger.info(f"Enviando resumen matutino del día {now.day:02d} {m_code} a usuarios autorizados.")
                        for uid in ALLOWED_USER_IDS:
                            try:
                                await send_morning_brief(app.bot, uid, now.day, m_code, today_events)
                            except Exception as e:
                                logger.error(f"Error enviando resumen matutino a {uid}: {e}")

                # 2. Alertas por horario puntual (solo si el modo es 'horario' o 'ambos')
                if REMINDER_MODE in ("horario", "ambos"):
                    now_minutes = now.hour * 60 + now.minute
                    for ev in today_events:
                        ev_key = f"{now.strftime('%Y-%m-%d')}_{ev.time_str}_{ev.account}_{ev.format}"
                        if ev_key in NOTIFIED_EVENTS:
                            continue
                        ev_minutes = ev.hour * 60 + ev.minute
                        if now_minutes >= ev_minutes and (now_minutes - ev_minutes) <= 15:
                            NOTIFIED_EVENTS.add(ev_key)
                            save_notified_events()
                            logger.info(f"Disparando recordatorio puntual: {ev.header}")
                            for uid in ALLOWED_USER_IDS:
                                try:
                                    await dispatch_single_event(app.bot, uid, ev)
                                except Exception as e:
                                    logger.error(f"Error enviando recordatorio a {uid}: {e}")

            await asyncio.sleep(REMINDER_CHECK_INTERVAL)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Error inesperado en reminder_daemon: {e}")
            await asyncio.sleep(REMINDER_CHECK_INTERVAL)


def _persist_reminder_mode_env(new_mode: str) -> None:
    """Actualiza REMINDER_MODE en .env para conservar la preferencia entre reinicios."""
    env_path = BOT_DIR / ".env"
    if not env_path.exists():
        return
    try:
        content = env_path.read_text(encoding="utf-8")
        if re.search(r"^REMINDER_MODE=.*$", content, flags=re.MULTILINE):
            updated = re.sub(r"^REMINDER_MODE=.*$", f"REMINDER_MODE={new_mode}", content, flags=re.MULTILINE)
        else:
            updated = content.rstrip() + f"\nREMINDER_MODE={new_mode}\n"
        env_path.write_text(updated, encoding="utf-8")
    except Exception as e:
        logger.warning(f"No se pudo persistir REMINDER_MODE en .env: {e}")


async def alertas_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Permite cambiar el modo de recordatorios desde Telegram: /alertas <matutino|horario|ambos|apagado>."""
    global REMINDER_MODE, REMINDERS_ENABLED
    if not is_authorized(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text(
            f"🔔 *Modo actual de alertas:* `{REMINDER_MODE}` (revisión cada `{REMINDER_CHECK_INTERVAL // 60} min`, inicio matutino `{MORNING_BRIEF_HOUR:02d}:00`).\n\n"
            "Para cambiarlo escribe:\n"
            "• `/alertas matutino` — 1 resumen al inicio del día\n"
            "• `/alertas horario` — Aviso puntual en cada publicación\n"
            "• `/alertas ambos` — Resumen matutino + avisos puntuales\n"
            "• `/alertas apagado` — Pausar todos los recordatorios automáticos",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    chosen = context.args[0].strip().lower()
    if chosen not in VALID_REMINDER_MODES:
        await update.message.reply_text(
            f"⚠️ Modo no válido. Opciones: `{', '.join(VALID_REMINDER_MODES)}`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    REMINDER_MODE = chosen
    REMINDERS_ENABLED = chosen != "apagado"
    _persist_reminder_mode_env(chosen)
    await update.message.reply_text(
        f"✅ Modo de recordatorios actualizado a: *{chosen}*.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def recordatorios_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    now = now_colombia()
    m_code = get_month_abbr(now)
    events = get_day_events(now.day, m_code)
    morning_key = f"{now.strftime('%Y-%m-%d')}_RESUMEN_MATUTINO"
    morning_status = "✅ ENVIADO" if morning_key in NOTIFIED_EVENTS else f"⏰ PENDIENTE (desde {MORNING_BRIEF_HOUR:02d}:00)"

    header_info = (
        f"🔔 *RECORDATORIOS AUTOMÁTICOS — HOY ({now.day:02d} {m_code})*\n"
        f"• *Modo activo:* `{REMINDER_MODE}` | *Revisión:* cada `{REMINDER_CHECK_INTERVAL // 60} min`\n"
        f"• *Resumen Matutino:* {morning_status}\n\n"
    )
    if not events:
        await update.message.reply_text(header_info + f"No hay publicaciones programadas en el plan para hoy ({now.day:02d} {m_code}).", parse_mode=ParseMode.MARKDOWN)
        return

    now_minutes = now.hour * 60 + now.minute
    txt = header_info
    for ev in events:
        ev_key = f"{now.strftime('%Y-%m-%d')}_{ev.time_str}_{ev.account}_{ev.format}"
        ev_minutes = ev.hour * 60 + ev.minute
        if ev_key in NOTIFIED_EVENTS:
            status = "✅ *NOTIFICADO / DISPARADO*"
        elif now_minutes > ev_minutes + 15:
            status = "⏳ *HORARIO PASADO*"
        else:
            diff = ev_minutes - now_minutes
            status = f"⏰ *PENDIENTE (en ~{diff} min)*" if diff > 0 else "⚡ *HORA DE PUBLICAR*"
        txt += f"• `{ev.time_str}` — *{ev.account}* ({ev.channel})\n  Formato: {ev.format}\n  Estado: {status}\n\n"
    txt += "💡 _Cambia el modo cuando quieras con `/alertas matutino`, `/alertas horario`, `/alertas ambos` o `/alertas apagado`._"
    for chunk in split_text_blocks_safe(txt, max_len=3600):
        try:
            await update.message.reply_text(chunk, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            await update.message.reply_text(chunk.replace("*", "").replace("`", ""))


async def proximo_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    now = now_colombia()
    m_code = get_month_abbr(now)
    events = get_day_events(now.day, m_code)
    now_minutes = now.hour * 60 + now.minute
    upcoming = [ev for ev in events if (ev.hour * 60 + ev.minute) >= now_minutes]
    if not upcoming:
        await update.message.reply_text("🎉 ¡Completaste o ya pasaron todas las publicaciones programadas de hoy!")
        return
    next_ev = upcoming[0]
    diff = (next_ev.hour * 60 + next_ev.minute) - now_minutes
    msg = (
        f"⏰ *PRÓXIMA PUBLICACIÓN EN AGENDA*\n\n"
        f"• *Hora:* `{next_ev.time_str}` (en ~{diff} minutos)\n"
        f"• *Cuenta:* `{next_ev.account}`\n"
        f"• *Canal:* `{next_ev.channel}`\n"
        f"• *Formato:* {next_ev.format}\n"
    )
    if next_ev.objective:
        msg += f"• *Objetivo:* {next_ev.objective}\n"
    if next_ev.stickers:
        msg += f"• *Sticker:* {next_ev.stickers}\n"
    try:
        await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)
    except Exception:
        await update.message.reply_text(msg.replace("*", "").replace("`", ""))


async def test_recordatorio_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update.effective_user.id):
        return
    now = now_colombia()
    events = get_day_events(now.day, get_month_abbr(now))
    if not events:
        await update.message.reply_text("No hay eventos en la agenda para disparar prueba.")
        return
    sample_ev = events[0]
    await update.message.reply_text("🧪 Disparando prueba de recordatorio proactivo inmediato a tu chat...")
    await dispatch_single_event(context.bot, update.effective_user.id, sample_ev)


# ========================================================================================
# 5. MOTOR CONVERSACIONAL CON GEMINI API (ARQUITECTO LÚCIDO)
# ========================================================================================

async def handle_natural_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Procesa botones del teclado principal o consultas abiertas en lenguaje natural."""
    if not is_authorized(update.effective_user.id):
        return

    text = (update.message.text or "").strip()

    # 1. Interceptar botones rápidos del teclado
    if text == "📅 ¿Qué publico hoy?":
        await hoy_cmd(update, context)
        return
    elif text == "🌅 ¿Qué toca mañana?":
        await manana_cmd(update, context)
        return
    elif text in ["🔔 Recordatorios", "/recordatorios"]:
        await recordatorios_cmd(update, context)
        return
    elif text in ["⏰ Próxima Publicación", "/proximo"]:
        await proximo_cmd(update, context)
        return
    elif text == "🖤 Lucas Koz":
        await show_avatar_menu(
            update,
            "lucas",
            "🖤 LUCAS KOZ (@lucaskoz_) — Taller Unicornio",
            AVATARES_DIR / "Lucas_Unicornio" / "00_CALENDARIO_Y_COPIES_LUCAS.txt",
        )
        return
    elif text == "🔹 Verita":
        await show_avatar_menu(
            update,
            "verita",
            "🔹 VERITA (@verita.ia) — CEO Sintético & Captación B2B",
            AVATARES_DIR / "Verita" / "00_CALENDARIO_Y_COPIES_VERITA.txt",
        )
        return
    elif text == "🕯️ Emilia Paz":
        await show_avatar_menu(
            update,
            "emilia",
            "🕯️ EMILIA PAZ (@emiliapaz.zen) — Velas Botánicas & Kits B2B",
            AVATARES_DIR / "Emilia_Velas" / "00_CALENDARIO_Y_COPIES_EMILIA.txt",
        )
        return
    elif text == "🏛️ Éidolon Lab":
        await show_avatar_menu(
            update,
            "eidolon",
            "🏛️ ÉIDOLON LAB (@eidolon.lab) — Nave Nodriza",
            AVATARES_DIR / "Eidolon_Lab" / "00_LEEME_COPIES_Y_GUIA_REDES.txt",
        )
        return
    elif text == "🎬 Guiones Reels":
        reels_lucas = read_text_safe(REELS_LUCAS_TXT)[:1800]
        await update.message.reply_text(
            f"🎬 *GUIONES DE REELS BLACK FRIDAY (LUCAS KOZ):*\n```\n{reels_lucas}\n```\n"
            f"*(También están disponibles los bancos opcionales I2V de 12 Reels de Verita y 12 de Emilia Paz)*.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return
    elif text == "🔍 Buscar Imagen":
        await update.message.reply_text(
            "🔍 Escribe `/foto <palabra clave>` para recibir cualquier imagen al instante.\n\n"
            "Ejemplos:\n"
            "• `/foto subiendo_cierre` (Chompa Balaclava en taller Unicornio)\n"
            "• `/foto socios` (Joche y Verita con buso azul oscuro)\n"
            "• `/foto mirada_optica` (Macro óptica Verita)\n"
            "• `/foto 01_hero_mesa_vela` (Post 1 de Emilia Paz)",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    # 2. Si el usuario escribe el nombre de una imagen directamente o pide una foto
    if text.lower().startswith(("pásame ", "pasame ", "envíame ", "enviame ", "dame la foto ", "imagen ")):
        possible_img = CATALOG.find_image(text)
        if possible_img:
            await send_single_image(update, possible_img)
            return

    # 3. Consultar a Gemini API con contexto en vivo del proyecto si GEMINI_API_KEY está configurada
    if HAS_GENAI and GEMINI_API_KEY:
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            now_str = now_colombia().strftime("%Y-%m-%d %H:%M")
            sem2_ctx = read_text_safe(CALENDARIO_SEMANA2_TXT)[:95000]
            sample_files = ", ".join(sorted(k for k in CATALOG.images_by_relpath if not k.startswith("avatares/"))[:180])

            system_instruction = (
                "Eres el Director Operativo y Estratega de Contenido de Éidolon Lab (Arquetipo: Arquitecto Lúcido). "
                "Tu tono es sabio, sereno, riguroso y estructurado. "
                "Hablas con Joche (el Director Creativo Humano) a través de Telegram. "
                f"Fecha y hora actual: {now_str}. "
                "Reglas estrictas de vigencia y canon (DICIEMBRE 2026): "
                "1) Prioridad #1: Verita (@verita.ia) como Consultora de IA (agendamiento 24/7 B2B, Reels I2V). "
                "Prioridad #2: Emilia Paz (@emiliapaz.zen) con velas botánicas de cera de soya y Kits Corporativos/Navideños ($45k, $85k, $135k). "
                "Prioridad #3: Lucas Koz (@lucaskoz_) enfocado en Lifestyle y Agenda Cultural de Medellín (sin venta agresiva Unicornio). "
                "2) NUNCA sugieras repetir en Stories/Feed piezas marcadas en HISTORIAL YA PUBLICADO (como Carrusel 01 Mamba Mentality o las 8 Stories iniciales). "
                "3) Verita nunca usa anillos/relojes ni toma café; "
                "Emilia Paz (@emiliapaz.zen) vende velas de cera de soya pura y kits corporativos B2B ($45k, $85k, $135k). "
                "4) Si Joche te pide una imagen específica del catálogo, incluye al final de tu respuesta la etiqueta exacta "
                "[SEND_IMAGE: Avatares/Carpeta/archivo.jpg] usando rutas reales.\n\n"
                f"Rutas de imagen disponibles: {sample_files}\n\n"
                f"Calendario Maestro Unificado (SSOT):\n{sem2_ctx}"
            )

            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=text,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.3,
                ),
            )
            reply_txt = response.text or "Recibido."

            # Verificar si la respuesta de Gemini solicita adjuntar una imagen
            img_tags = re.findall(r"\[SEND_IMAGE:\s*([^\]]+)\]", reply_txt)
            clean_reply = re.sub(r"\[SEND_IMAGE:\s*[^\]]+\]", "", reply_txt).strip()

            await update.message.reply_text(clean_reply, reply_markup=MAIN_KEYBOARD)

            for tag in img_tags:
                found_p = CATALOG.find_image(tag.strip())
                if found_p:
                    await send_single_image(update, found_p)
            return
        except Exception as e:
            logger.error(f"Error en consulta Gemini: {e}")

    # 4. Fallback inteligente sin necesidad de API externa
    matched_img = CATALOG.find_image(text)
    if matched_img:
        await send_single_image(update, matched_img)
    else:
        await update.message.reply_text(
            "🏛️ Comando recibido. Usa los botones inferiores (`📅 ¿Qué publico hoy?`, `🖤 Lucas Koz`, `🔹 Verita`, `🕯️ Emilia Paz`) "
            "o escribe `/dia <número>` y `/foto <nombre>` para extraer cualquier pieza del laboratorio.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=MAIN_KEYBOARD,
        )


# ========================================================================================
# 6. PUNTO DE ENTRADA PRINCIPAL (CON BLOQUEO DE INSTANCIA ÚNICA)
# ========================================================================================

_LOCK_FILE_OBJ = None


def acquire_single_instance_lock() -> bool:
    """Evita ejecutar dos instancias paralelas haciendo polling (error 409 Conflict en Telegram)."""
    global _LOCK_FILE_OBJ
    lock_path = BOT_DIR / ".bot_eidolon.lock"
    try:
        _LOCK_FILE_OBJ = open(lock_path, "a+")
        if msvcrt is not None:
            _LOCK_FILE_OBJ.seek(0)
            msvcrt.locking(_LOCK_FILE_OBJ.fileno(), msvcrt.LK_NBLCK, 1)
        elif fcntl is not None:
            fcntl.flock(_LOCK_FILE_OBJ.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _LOCK_FILE_OBJ.seek(0)
        _LOCK_FILE_OBJ.truncate()
        _LOCK_FILE_OBJ.write(str(os.getpid()))
        _LOCK_FILE_OBJ.flush()
        return True
    except Exception as e:
        logger.error(f"Ya existe otra instancia activa de bot_eidolon.py (bloqueo en {lock_path.name}): {e}")
        return False


def main() -> None:
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "PEGA_AQUI_TU_TOKEN_DE_BOTFATHER":
        print("=" * 80)
        print("⚠️  FALTA CONFIGURAR EL TOKEN DE TELEGRAM EN EL ARCHIVO .env")
        print("1. Abre Telegram y busca a @BotFather")
        print("2. Envíale /newbot y sigue las instrucciones para obtener tu token.")
        print(f"3. Abre el archivo: {BOT_DIR / '.env'}")
        print("4. Pega tu token en TELEGRAM_BOT_TOKEN=... y vuelve a ejecutar este script.")
        print("=" * 80)
        return

    if not acquire_single_instance_lock():
        print("⛔ Abortando inicio: ya hay otra instancia activa del bot escuchando Telegram.")
        return

    print("=" * 80)
    print("🏛️  ÉIDOLON LAB ∃ — INICIANDO AGENTE DE TELEGRAM...")
    print(f"📁  Raíz del Proyecto: {PROJECT_ROOT}")
    print(f"🖼️  Imágenes Canónicas Indexadas: {len(CATALOG.images_by_token)}")
    print("⚡  Bot en línea. Presiona Ctrl+C para detener.")
    print("=" * 80)

    async def on_post_init(application: Application) -> None:
        asyncio.create_task(reminder_daemon(application))

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).post_init(on_post_init).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("hoy", hoy_cmd))
    app.add_handler(CommandHandler("manana", manana_cmd))
    app.add_handler(CommandHandler("dia", dia_cmd))
    app.add_handler(CommandHandler("foto", foto_cmd))
    app.add_handler(CommandHandler("recordatorios", recordatorios_cmd))
    app.add_handler(CommandHandler("alertas", alertas_cmd))
    app.add_handler(CommandHandler("proximo", proximo_cmd))
    app.add_handler(CommandHandler("test_recordatorio", test_recordatorio_cmd))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_natural_message))

    async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.error(f"Excepción capturada: {context.error}")

    app.add_error_handler(global_error_handler)
    app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()
