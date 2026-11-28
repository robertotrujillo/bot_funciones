import os
import re
import uuid
import smtplib
from email.message import EmailMessage
import requests
from dotenv import load_dotenv
from PIL import Image
import pyqrcode
import yt_dlp
import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, BotCommand

# Cargar variables de entorno desde el archivo .env
load_dotenv()

TOKEN_TELEGRAM = os.getenv("TELEGRAM_TOKEN")
CORREO_EMISOR = os.getenv("EMAIL_USER")
CORREO_PASS = os.getenv("EMAIL_PASS")

# Lista de IDs de Telegram autorizados para enviar correos (separados por comas en .env)
usuarios_raw = os.getenv("ALLOWED_USERS", "")
USUARIOS_PERMITIDOS = [int(uid.strip()) for uid in usuarios_raw.split(",") if uid.strip().isdigit()]

if not TOKEN_TELEGRAM:
    raise ValueError("Error crítico: No se encontró TELEGRAM_TOKEN en el archivo .env")

# Inicializar el bot con 8 hilos para atender a varios usuarios a la vez sin bloqueos
bot = telebot.TeleBot(TOKEN_TELEGRAM, num_threads=8)


def configurar_menu_comandos():
    """Registra los comandos en el botón de Menú azul de Telegram."""
    comandos = [
        BotCommand("start", "Abrir el menú principal"),
        BotCommand("pdf", "Convertir una imagen a PDF"),
        BotCommand("qr", "Generar un código QR"),
        BotCommand("youtube", "Descargar vídeo de YouTube"),
        BotCommand("correo", "Enviar un correo electrónico"),
    ]
    bot.set_my_commands(comandos)


def obtener_teclado():
    """Devuelve el teclado persistente con las opciones principales."""
    board = ReplyKeyboardMarkup(row_width=2, resize_keyboard=True, one_time_keyboard=False)
    board.add(
        KeyboardButton("PDF"),
        KeyboardButton("QR"),
        KeyboardButton("Youtube"),
        KeyboardButton("Correo")
    )
    return board


def es_cambio_de_opcion(message):
    """Permite cambiar de función en cualquier momento pulsando otro botón o comando."""
    if message.text:
        texto = message.text.lower().lstrip('/')
        if texto in ["start", "help"]:
            mensaje_bienvenida(message)
            return True
        if texto in ["pdf", "qr", "youtube", "correo"]:
            elegir(message)
            return True
    return False


@bot.message_handler(commands=["start", "help"])
def mensaje_bienvenida(message):
    bot.clear_step_handler_by_chat_id(message.chat.id)
    texto = (
        "Elige una opción del teclado o usa los comandos:\n"
        "• Pasar imagen a /pdf\n"
        "• Crear código /qr\n"
        "• Descargar vídeo de /youtube\n"
        "• Enviar /correo"
    )
    bot.send_message(message.chat.id, texto, reply_markup=obtener_teclado())


@bot.message_handler(commands=["pdf", "qr", "youtube", "correo"])
@bot.message_handler(func=lambda m: m.text and m.text.lower() in ["pdf", "qr", "youtube", "correo"])
def elegir(message):
    bot.clear_step_handler_by_chat_id(message.chat.id)
    opcion = message.text.lower().lstrip('/')

    if opcion == "pdf":
        bot.send_message(message.chat.id, "Manda la imagen que quieres convertir a PDF:")
        bot.register_next_step_handler(message, convertir_pdf)

    elif opcion == "qr":
        bot.send_message(message.chat.id, "Manda la URL o el texto para el código QR:")
        bot.register_next_step_handler(message, convertir_qr)

    elif opcion == "youtube":
        bot.send_message(message.chat.id, "Manda la URL del vídeo de YouTube:")
        bot.register_next_step_handler(message, descargar_video)

    elif opcion == "correo":
        if message.from_user.id not in USUARIOS_PERMITIDOS:
            bot.send_message(
                message.chat.id,
                f"No tienes permiso para enviar correos.\nTu ID de usuario es: `{message.from_user.id}`",
                parse_mode="Markdown",
                reply_markup=obtener_teclado()
            )
            return

        bot.send_message(message.chat.id, "Introduce la dirección de correo de destino:")
        bot.register_next_step_handler(message, solicitar_mensaje)


# --- 1. FUNCIÓN PDF ---
def convertir_pdf(message):
    if es_cambio_de_opcion(message):
        return

    if not message.photo:
        bot.send_message(
            message.chat.id,
            "Eso no es una imagen. Vuelve a intentarlo o elige otra opción:",
            reply_markup=obtener_teclado()
        )
        return

    uid = uuid.uuid4().hex[:8]
    image_path = f"{message.chat.id}_{uid}_img.jpg"
    pdf_output = f"{message.chat.id}_{uid}_doc.pdf"

    try:
        bot.send_chat_action(message.chat.id, "upload_document")
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)

        with open(image_path, "wb") as image_file:
            image_file.write(downloaded_file)

        with Image.open(image_path) as img:
            img_rgb = img.convert("RGB")
            img_rgb.save(pdf_output, "PDF", resolution=100.0)

        with open(pdf_output, "rb") as pdf_file:
            bot.send_document(
                message.chat.id,
                pdf_file,
                caption="Aquí tienes tu PDF.",
                reply_markup=obtener_teclado()
            )

    except Exception as e:
        bot.send_message(message.chat.id, f"Error al crear el PDF: {e}", reply_markup=obtener_teclado())

    finally:
        for archivo in (image_path, pdf_output):
            if os.path.exists(archivo):
                os.remove(archivo)


# --- 2. FUNCIÓN QR ---
def convertir_qr(message):
    if es_cambio_de_opcion(message):
        return

    if not message.text:
        bot.send_message(
            message.chat.id,
            "Debes enviar un texto o enlace válido.",
            reply_markup=obtener_teclado()
        )
        return

    uid = uuid.uuid4().hex[:8]
    qr_path = f"{message.chat.id}_{uid}_qr.png"

    try:
        bot.send_chat_action(message.chat.id, "upload_document")
        generar_qr = pyqrcode.create(message.text)
        generar_qr.png(qr_path, scale=6)

        with open(qr_path, "rb") as codigo_qr:
            bot.send_document(
                message.chat.id,
                codigo_qr,
                caption="Aquí tienes tu código QR.",
                reply_markup=obtener_teclado()
            )

    except Exception as e:
        bot.send_message(message.chat.id, f"Error al generar el QR: {e}", reply_markup=obtener_teclado())

    finally:
        if os.path.exists(qr_path):
            os.remove(qr_path)


# --- 3. FUNCIÓN YOUTUBE (yt-dlp + FFmpeg) ---
def descargar_video(message):
    if es_cambio_de_opcion(message):
        return

    if not message.text:
        bot.send_message(
            message.chat.id,
            "Envía un enlace válido de YouTube.",
            reply_markup=obtener_teclado()
        )
        return

    uid = uuid.uuid4().hex[:8]
    plantilla_salida = f"{message.chat.id}_{uid}_video.%(ext)s"
    descarga = None

    opciones = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": plantilla_salida,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "ios", "web"]
            }
        },
    }

    try:
        bot.send_message(message.chat.id, "Descargando vídeo, espera un momento...")
        bot.send_chat_action(message.chat.id, "upload_video")

        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(message.text.strip(), download=True)
            descarga = ydl.prepare_filename(info)

            base, _ = os.path.splitext(descarga)
            if os.path.exists(f"{base}.mp4"):
                descarga = f"{base}.mp4"

        if not descarga or not os.path.exists(descarga):
            raise Exception("No se pudo obtener el archivo del vídeo.")

        tamano_mb = os.path.getsize(descarga) / (1024 * 1024)
        if tamano_mb < 49:
            bot.send_chat_action(message.chat.id, "upload_video")
            with open(descarga, "rb") as video_file:
                bot.send_video(message.chat.id, video_file, reply_markup=obtener_teclado())
        else:
            bot.send_message(
                message.chat.id,
                f"El vídeo pesa {tamano_mb:.1f} MB (supera el límite de 50 MB de Telegram). Subiendo a file.io..."
            )
            link = upload_to_fileio(descarga)
            bot.send_message(
                message.chat.id,
                f"Enlace de descarga (un solo uso): {link}",
                reply_markup=obtener_teclado()
            )

    except Exception as e:
        bot.send_message(message.chat.id, f"Hubo un error con el vídeo: {e}", reply_markup=obtener_teclado())

    finally:
        if descarga and os.path.exists(descarga):
            os.remove(descarga)


def upload_to_fileio(file_path):
    url = "https://file.io"
    with open(file_path, "rb") as file:
        response = requests.post(url, files={"file": file}, timeout=120)

    response.raise_for_status()
    data = response.json()

    if data.get("success"):
        return data["link"]
    raise Exception(data.get("message", "Error desconocido en file.io"))


# --- 4. FUNCIÓN CORREO ---
def solicitar_mensaje(message):
    if es_cambio_de_opcion(message):
        return

    if not message.text:
        bot.send_message(message.chat.id, "Dirección de correo no válida.", reply_markup=obtener_teclado())
        return

    correo_destino = message.text.strip()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", correo_destino):
        bot.send_message(
            message.chat.id,
            "El formato del correo no es válido. Vuelve a intentarlo o elige otra opción:",
            reply_markup=obtener_teclado()
        )
        return

    bot.send_message(message.chat.id, "Escribe el mensaje que deseas enviar:")
    bot.register_next_step_handler(message, enviar_correo, correo_destino)


def enviar_correo(message, correo_destino):
    if es_cambio_de_opcion(message):
        return

    if not message.text:
        bot.send_message(message.chat.id, "El mensaje debe ser texto.", reply_markup=obtener_teclado())
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        email = EmailMessage()
        email["From"] = CORREO_EMISOR
        email["To"] = correo_destino
        email["Subject"] = "Mensaje enviado desde Bot de Telegram"
        email.set_content(message.text)

        with smtplib.SMTP("smtp.gmail.com", 587) as conexion:
            conexion.starttls()
            conexion.login(CORREO_EMISOR, CORREO_PASS)
            conexion.send_message(email)

        bot.send_message(message.chat.id, "Correo enviado exitosamente.", reply_markup=obtener_teclado())

    except Exception as e:
        bot.send_message(message.chat.id, f"Error al enviar el correo: {e}", reply_markup=obtener_teclado())


# --- MANEJADOR POR DEFECTO ---
@bot.message_handler(func=lambda message: True)
def mensaje_desconocido(message):
    if message.text and message.text.startswith('/'):
        bot.reply_to(
            message,
            f"⚠️ El comando '{message.text}' no existe. Elige una opción del teclado:",
            reply_markup=obtener_teclado()
        )
    else:
        bot.reply_to(
            message,
            "Elige una opción del teclado o escribe /start:",
            reply_markup=obtener_teclado()
        )


if __name__ == "__main__":
    configurar_menu_comandos()
    print("Iniciando bot con 8 hilos...")
    bot.infinity_polling()