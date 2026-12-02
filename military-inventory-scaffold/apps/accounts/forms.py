from django import forms

from .models import User


class UsuarioForm(forms.ModelForm):
    """Alta/edición de usuarios (H-01) — sin exponer `is_superuser`/`is_staff`,
    que ya no tienen función real sin el admin de Django. La contraseña se
    pide solo al crear; para restablecerla en edición hay una vista aparte
    (`usuario_restablecer_password`, vía `SetPasswordForm`)."""

    password = forms.CharField(
        label="Contraseña", widget=forms.PasswordInput, required=False
    )
    password_confirmar = forms.CharField(
        label="Confirmar contraseña", widget=forms.PasswordInput, required=False
    )

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "role", "modulos", "is_active"]
        labels = {
            "first_name": "Nombres",
            "last_name": "Apellidos",
            "role": "Rol",
            "modulos": "Módulos",
            "is_active": "Activo",
        }

    def __init__(self, *args, es_edicion=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.es_edicion = es_edicion
        if es_edicion:
            del self.fields["password"]
            del self.fields["password_confirmar"]
        else:
            del self.fields["is_active"]
        # Optional in the POST: an omitted value keeps the current one (or SIGA
        # for a new user), so older clients/scripts don't break (issue #38).
        self.fields["modulos"].required = False
        self.fields["modulos"].help_text = (
            "Rol aplica solo a SIGA. Un administrador siempre tiene ambos módulos."
        )

    def clean(self):
        cleaned = super().clean()
        # An administrador always has both modules (issue #38); the model's
        # save() enforces it too, this keeps the form's data consistent.
        if not cleaned.get("modulos"):
            cleaned["modulos"] = self.instance.modulos or User.Modulos.SIGA
        if cleaned.get("role") == User.Role.ADMIN:
            cleaned["modulos"] = User.Modulos.AMBOS
        if not self.es_edicion:
            password = cleaned.get("password")
            if not password:
                self.add_error("password", "La contraseña es obligatoria.")
            elif password != cleaned.get("password_confirmar"):
                self.add_error("password_confirmar", "Las contraseñas no coinciden.")
        return cleaned
