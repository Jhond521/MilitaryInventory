"""Log de Inteligencia (issue #38, RF-29).

A `Persona` is registered once (cédula, nombres, celular, foto). Every time
that person passes through, a `Paso` is appended with procedencia, destino,
the server's date/time and the user who logged it. Pasos are append-only:
there is no edit or delete anywhere. Only an ADMIN may correct a persona's
nombres/celular/foto; the cédula never changes.

Nothing here is a SIGA `Movimiento` and it must never show up in SIGA screens
(module isolation, RF-28).
"""
import unicodedata
import uuid

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

solo_digitos = RegexValidator(r"^\d+$", "Solo dígitos, sin puntos ni espacios.")


def normalizar_texto(texto: str) -> str:
    """Lowercase without accents, for accent-insensitive search on any DB."""
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).lower().strip()


def ruta_foto(_instance, _filename):
    # Random name: the cédula (personal data) never goes into a storage key.
    return f"inteligencia/personas/{uuid.uuid4().hex}.jpg"


class Persona(models.Model):
    cedula = models.CharField(
        "cédula", max_length=20, unique=True, validators=[solo_digitos]
    )
    nombres = models.CharField("nombres", max_length=150)
    nombres_busqueda = models.CharField(max_length=150, editable=False, db_index=True)
    celular = models.CharField(
        "celular", max_length=15, validators=[solo_digitos]
    )
    foto = models.ImageField("foto", upload_to=ruta_foto)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="registrado por",
    )
    creado_en = models.DateTimeField("registrado el", auto_now_add=True)

    class Meta:
        verbose_name = "persona"
        verbose_name_plural = "personas"
        ordering = ["nombres"]

    def __str__(self):
        return f"{self.nombres} (C.C. {self.cedula})"

    def save(self, *args, **kwargs):
        self.nombres_busqueda = normalizar_texto(self.nombres)
        super().save(*args, **kwargs)

    @property
    def foto_url(self):
        """Authenticated photo URL, versioned by the stored file name. Every new
        photo gets a new UUID name, so the URL changes with it and the browser
        can't keep showing a cached old photo after an edit."""
        version = self.foto.name.rsplit("/", 1)[-1].split(".")[0][:12] if self.foto else ""
        return f"{reverse('inteligencia:persona_foto', args=[self.pk])}?v={version}"

    @property
    def ultimo_paso(self):
        return self.pasos.order_by("-fecha_hora", "-pk").first()


class Paso(models.Model):
    persona = models.ForeignKey(
        Persona, on_delete=models.PROTECT, related_name="pasos", verbose_name="persona"
    )
    procedencia = models.CharField("procedencia", max_length=150)
    destino = models.CharField("destino", max_length=150)
    fecha_hora = models.DateTimeField("fecha y hora", auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="registrado por",
    )

    class Meta:
        verbose_name = "paso"
        verbose_name_plural = "pasos"
        ordering = ["-fecha_hora", "-pk"]

    def __str__(self):
        return f"{self.persona.cedula} · {self.fecha_hora:%Y-%m-%d %H:%M}"
