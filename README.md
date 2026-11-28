# Bot Multifunción de Telegram

Bot de Telegram desarrollado en Python que integra varias utilidades prácticas en un solo lugar, con gestión segura de credenciales y soporte multihilo.

## Funcionalidades

- **Imagen a PDF (`/pdf`):** Convierte cualquier fotografía o captura de pantalla enviada al chat en un documento PDF respetando sus dimensiones originales.
- **Generador de Códigos QR (`/qr`):** Crea códigos QR en alta calidad (`.png`) a partir de cualquier enlace o texto.
- **Descarga de YouTube (`/youtube`):** Descarga vídeos en máxima calidad en formato `.mp4` (mediante `yt-dlp` y `FFmpeg`). Si el archivo supera el límite de 50 MB de Telegram, lo sube automáticamente a `file.io` y devuelve un enlace de descarga directa.
- **Envío de Correos (`/correo`):** Permite enviar correos electrónicos a través de Gmail (SMTP) restringido mediante una lista blanca de usuarios autorizados.

## Requisitos previos

- Python 3.9 o superior.
- Un token de bot obtenido desde [@BotFather](https://t.me/BotFather).
- Una cuenta de Gmail con **Verificación en dos pasos** activada y una **Contraseña de aplicación** generada.
