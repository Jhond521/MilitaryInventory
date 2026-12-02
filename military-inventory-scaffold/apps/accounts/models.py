"""System users (RF-01).

The 6 operators authenticate with email + password and must be in
settings.AUTHORIZED_EMAILS. There are three roles:

- ADMIN    (administrador): full control over master data, altas/bajas,
  custom fields and users, plus movements.
- ENLACE   (enlace): read/search and register movements only.
- CONSULTA (consulta, issue #35 / RF-25): read/search only — no action at
  all. Created by an ADMIN in any number, and exempt from the email
  allowlist (see apps.accounts.backends).

Orthogonal to the role, every user has access to one or both modules
(issue #38 / RF-28): SIGA (armamento/consumo) and the Log de Inteligencia.
An ADMIN always has both. A user without a module can't see anything of it
(enforced by apps.accounts.middleware.ModuloMiddleware). Inteligencia-only
users are exempt from the email allowlist, like CONSULTA.

Soldiers are NOT users — see apps.inventory.models.Soldado.
"""
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Manager for a user model that logs in with email instead of username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)  # all users reach the admin site
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.ADMIN)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        ENLACE = "ENLACE", "Enlace"
        CONSULTA = "CONSULTA", "Consulta"

    class Modulos(models.TextChoices):
        SIGA = "SIGA", "SIGA"
        INTELIGENCIA = "INTELIGENCIA", "Log de Inteligencia"
        AMBOS = "AMBOS", "Ambos"

    username = None  # login is by email
    email = models.EmailField("correo", unique=True)
    role = models.CharField(
        "rol", max_length=10, choices=Role.choices, default=Role.ENLACE
    )
    modulos = models.CharField(
        "módulos", max_length=12, choices=Modulos.choices, default=Modulos.SIGA
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        # David, as administrador, always sees both modules (issue #38).
        if self.role == self.Role.ADMIN:
            self.modulos = self.Modulos.AMBOS
        super().save(*args, **kwargs)

    @property
    def tiene_siga(self) -> bool:
        return self.role == self.Role.ADMIN or self.modulos in (
            self.Modulos.SIGA,
            self.Modulos.AMBOS,
        )

    @property
    def tiene_inteligencia(self) -> bool:
        return self.role == self.Role.ADMIN or self.modulos in (
            self.Modulos.INTELIGENCIA,
            self.Modulos.AMBOS,
        )

    @property
    def tiene_ambos(self) -> bool:
        return self.tiene_siga and self.tiene_inteligencia

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN

    @property
    def is_consulta_role(self) -> bool:
        return self.role == self.Role.CONSULTA

    @property
    def puede_operar(self) -> bool:
        """True for the roles that may register movements (ADMIN, ENLACE)."""
        return self.role in (self.Role.ADMIN, self.Role.ENLACE)
