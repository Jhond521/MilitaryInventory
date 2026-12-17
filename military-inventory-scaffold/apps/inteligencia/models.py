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
from django.db import IntegrityError, models, transaction
from django.urls import reverse

solo_digitos = RegexValidator(r"^\d+$", "Solo dígitos, sin puntos ni espacios.")


def normalizar_texto(texto: str) -> str:
    """Lowercase without accents, for accent-insensitive search on any DB."""
    descompuesto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).lower().strip()


def ruta_foto(_instance, _filename):
    # Random name: the cédula (personal data) never goes into a storage key.
    return f"inteligencia/personas/{uuid.uuid4().hex}.jpg"


def ruta_foto_vehiculo(_instance, _filename):
    return f"inteligencia/vehiculos/{uuid.uuid4().hex}.jpg"


PLACA_REGEX = r"^[A-Z]{3}(\d{3}|\d{2}[A-Z])$"
placa_valida = RegexValidator(
    PLACA_REGEX, "Placa colombiana: 3 letras y 3 números (JCP930) o, de moto, ABC12D."
)


def normalizar_placa(texto: str) -> str:
    """Uppercase, no spaces or hyphens: "jcp 930" -> "JCP930"."""
    return "".join(c for c in (texto or "") if c not in " -.").upper()


def _version_foto(campo) -> str:
    return campo.name.rsplit("/", 1)[-1].split(".")[0][:12] if campo else ""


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
        url = reverse("inteligencia:persona_foto", args=[self.pk])
        return f"{url}?v={_version_foto(self.foto)}"

    @property
    def ultimo_paso(self):
        return self.pasos.order_by("-fecha_hora", "-pk").first()


class TipoVehiculo(models.Model):
    """Self-growing catalog (issue #46): typing a tipo that matches an existing
    one, ignoring case, accents and extra spaces, reuses it; otherwise a new one
    is created. There is no screen to edit or merge tipos (P-13)."""

    nombre = models.CharField("tipo de vehículo", max_length=60)
    nombre_busqueda = models.CharField(max_length=60, unique=True, editable=False)

    class Meta:
        verbose_name = "tipo de vehículo"
        verbose_name_plural = "tipos de vehículo"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        self.nombre = " ".join(self.nombre.split())
        self.nombre_busqueda = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)

    @classmethod
    def obtener_o_crear(cls, nombre: str) -> "TipoVehiculo | None":
        nombre = " ".join((nombre or "").split())
        if not nombre:
            return None
        clave = normalizar_texto(nombre)
        existente = cls.objects.filter(nombre_busqueda=clave).first()
        if existente:
            return existente
        try:
            with transaction.atomic():
                return cls.objects.create(nombre=nombre)
        except IntegrityError:  # created concurrently a moment ago
            return cls.objects.get(nombre_busqueda=clave)


class Paso(models.Model):
    """One ingreso of a persona into the unit. The UI calls it "Ingreso"
    (issue #46); the model, URLs and CSS keep the original name."""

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
    # Vehicle of this ingreso (issue #46), all optional.
    tipo_vehiculo = models.ForeignKey(
        TipoVehiculo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="pasos",
        verbose_name="tipo de vehículo",
    )
    placa = models.CharField(
        "placa", max_length=6, blank=True, db_index=True, validators=[placa_valida]
    )
    foto_vehiculo = models.ImageField(
        "foto del vehículo", upload_to=ruta_foto_vehiculo, blank=True
    )

    class Meta:
        verbose_name = "paso"
        verbose_name_plural = "pasos"
        ordering = ["-fecha_hora", "-pk"]

    def __str__(self):
        return f"{self.persona.cedula} · {self.fecha_hora:%Y-%m-%d %H:%M}"

    @property
    def foto_vehiculo_url(self):
        if not self.foto_vehiculo:
            return ""
        url = reverse("inteligencia:paso_foto_vehiculo", args=[self.pk])
        return f"{url}?v={_version_foto(self.foto_vehiculo)}"
