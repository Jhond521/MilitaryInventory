import re

from django import forms
from django.core.files.uploadedfile import UploadedFile

from .fotos import procesar_foto
from .models import PLACA_REGEX, Paso, Persona, TipoVehiculo, normalizar_placa


def normalizar_cedula(valor: str) -> str:
    """Same normalization as SoldadoForm (RF-21): dots and spaces away."""
    return (valor or "").replace(".", "").replace(" ", "").strip()


class CedulaForm(forms.Form):
    cedula = forms.CharField(
        label="Cédula de ciudadanía",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "inputmode": "numeric",
                "autocomplete": "off",
                "autofocus": True,
                "class": "siga-intel-cedula-input",
                "placeholder": "Ej. 1012345678",
            }
        ),
    )

    def clean_cedula(self):
        cedula = normalizar_cedula(self.cleaned_data["cedula"])
        if not (cedula.isascii() and cedula.isdigit()):
            raise forms.ValidationError("La cédula solo admite dígitos.")
        return cedula


def _widget_foto(requerida=True, label="Foto"):
    return forms.FileField(
        label=label,
        required=requerida,
        widget=forms.FileInput(
            # No `capture`: on phones it would force the camera and hide the
            # gallery. Live camera capture is done in _foto_input.html instead.
            attrs={"accept": "image/*"}
        ),
        error_messages={"required": "La foto es obligatoria."},
    )


class _PersonaBaseForm(forms.ModelForm):
    class Meta:
        model = Persona
        fields = ["nombres", "celular", "foto"]
        widgets = {
            "celular": forms.TextInput(attrs={"type": "tel", "inputmode": "tel"}),
        }

    def clean_celular(self):
        celular = re.sub(r"[\s\-\.\(\)]", "", self.cleaned_data["celular"] or "")
        if celular.startswith("+"):
            celular = celular[1:]
        if not (celular.isascii() and celular.isdigit() and 7 <= len(celular) <= 15):
            raise forms.ValidationError("El celular debe tener entre 7 y 15 dígitos.")
        return celular

    def clean_nombres(self):
        return " ".join(self.cleaned_data["nombres"].split())

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        if not isinstance(foto, UploadedFile):
            return foto
        return procesar_foto(foto)


class PersonaNuevaForm(_PersonaBaseForm):
    foto = _widget_foto(requerida=True)


class PersonaEditarForm(_PersonaBaseForm):
    """ADMIN-only correction of a persona (issue #38). The cédula is not a
    field here: it never changes. Leaving Foto empty keeps the current one."""

    foto = _widget_foto(requerida=False)

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        if not isinstance(foto, UploadedFile):
            return self.instance.foto  # nothing uploaded: keep the current photo
        return procesar_foto(foto)


class PasoForm(forms.ModelForm):
    """Procedencia/destino plus the optional vehicle of the ingreso (issue #46).
    `tipo_vehiculo` is free text resolved by `guardar()` against the
    self-growing TipoVehiculo catalog, so it is not a model field here."""

    tipo_vehiculo = forms.CharField(
        label="Tipo de vehículo",
        required=False,
        max_length=60,
        widget=forms.TextInput(
            attrs={"list": "lista-tipos-vehiculo", "autocomplete": "off",
                   "placeholder": "Ej. Moto, Camioneta"}
        ),
    )
    placa = forms.CharField(
        label="Placa",
        required=False,
        max_length=8,  # room for a typed space or hyphen; stored as 6
        widget=forms.TextInput(
            attrs={"autocapitalize": "characters", "autocomplete": "off",
                   "placeholder": "Ej. JCP930", "class": "siga-intel-placa-input"}
        ),
    )
    foto_vehiculo = _widget_foto(requerida=False, label="Foto del vehículo")

    class Meta:
        model = Paso
        fields = ["procedencia", "destino", "placa", "foto_vehiculo"]
        widgets = {
            "procedencia": forms.TextInput(attrs={"list": "lista-procedencias"}),
            "destino": forms.TextInput(attrs={"list": "lista-destinos"}),
        }

    field_order = ["procedencia", "destino", "tipo_vehiculo", "placa", "foto_vehiculo"]
    CAMPOS_VEHICULO = ("tipo_vehiculo", "placa", "foto_vehiculo")

    def clean_procedencia(self):
        return " ".join(self.cleaned_data["procedencia"].split())

    def clean_destino(self):
        return " ".join(self.cleaned_data["destino"].split())

    def clean_tipo_vehiculo(self):
        return " ".join(self.cleaned_data["tipo_vehiculo"].split())

    def clean_placa(self):
        placa = normalizar_placa(self.cleaned_data["placa"])
        if placa and not re.fullmatch(PLACA_REGEX, placa):
            raise forms.ValidationError(
                "Placa inválida. Use 3 letras y 3 números (JCP930) o, de moto, "
                "3 letras, 2 números y 1 letra (ABC12D)."
            )
        return placa

    def clean_foto_vehiculo(self):
        foto = self.cleaned_data.get("foto_vehiculo")
        if not isinstance(foto, UploadedFile):
            return None
        return procesar_foto(foto)

    def campos_principales(self):
        return [f for f in self if f.name not in self.CAMPOS_VEHICULO]

    def campos_vehiculo(self):
        return [f for f in self if f.name in self.CAMPOS_VEHICULO]

    def guardar(self, persona, usuario):
        """Create the Paso; call inside the view's transaction."""
        paso = self.save(commit=False)
        paso.persona = persona
        paso.usuario = usuario
        paso.tipo_vehiculo = TipoVehiculo.obtener_o_crear(self.cleaned_data["tipo_vehiculo"])
        paso.save()
        return paso
