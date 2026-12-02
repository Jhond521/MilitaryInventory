import re

from django import forms
from django.core.files.uploadedfile import UploadedFile

from .fotos import procesar_foto
from .models import Paso, Persona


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


def _widget_foto(requerida=True):
    return forms.FileField(
        label="Foto",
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
    class Meta:
        model = Paso
        fields = ["procedencia", "destino"]
        widgets = {
            "procedencia": forms.TextInput(attrs={"list": "lista-procedencias"}),
            "destino": forms.TextInput(attrs={"list": "lista-destinos"}),
        }

    def clean_procedencia(self):
        return " ".join(self.cleaned_data["procedencia"].split())

    def clean_destino(self):
        return " ".join(self.cleaned_data["destino"].split())
