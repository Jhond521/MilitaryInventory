"""Photo handling for the Log de Inteligencia (issue #38 AC-14, ADR-0009).

Every upload is decoded with Pillow, rotated per its EXIF orientation,
shrunk to at most 1280 px on its longest side and re-encoded as JPEG. That
keeps each photo around 100–300 KB (storage cost is what David asked about)
and strips EXIF metadata such as GPS coordinates.
"""
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 10 * 1024 * 1024
MAX_LADO = 1280
CALIDAD_JPEG = 80


def procesar_foto(archivo) -> ContentFile:
    if archivo.size > MAX_BYTES:
        raise ValidationError("La foto pesa más de 10 MB. Tome una foto más liviana.")
    try:
        imagen = Image.open(archivo)
        imagen.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValidationError("El archivo no es una imagen válida (use JPG o PNG).") from exc
    imagen = ImageOps.exif_transpose(imagen)
    if imagen.mode != "RGB":
        imagen = imagen.convert("RGB")
    imagen.thumbnail((MAX_LADO, MAX_LADO), Image.Resampling.LANCZOS)
    salida = BytesIO()
    imagen.save(salida, format="JPEG", quality=CALIDAD_JPEG, optimize=True)
    return ContentFile(salida.getvalue(), name="foto.jpg")
