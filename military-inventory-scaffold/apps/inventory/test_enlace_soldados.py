"""Issue #43: el rol ENLACE puede añadir soldados (no editarlos ni borrarlos)."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Compania, Peloton, Soldado, Unidad
from .tests import _PLAIN_STATIC_STORAGE
from .views import SESSION_KEY


@override_settings(STORAGES=_PLAIN_STATIC_STORAGE)
class EnlaceAgregaSoldadosTests(TestCase):
    def setUp(self):
        unidad = Unidad.objects.create(nombre="Batallón de Prueba")
        self.compania = Compania.objects.create(unidad=unidad, nombre="Alcatraz")
        self.otra = Compania.objects.create(unidad=unidad, nombre="ASPC")
        self.peloton = Peloton.objects.create(compania=self.compania, nombre="Alcatraz 1")
        self.peloton_otra = Peloton.objects.create(compania=self.otra, nombre="ASPC 1")
        self.existente = Soldado.objects.create(
            apellidos_nombres="Pérez Juan", cedula="999", compania=self.compania,
            peloton=self.peloton,
        )
        user_model = get_user_model()
        self.enlace = user_model.objects.create_user(
            email="enlace@example.com", password="x", role=user_model.Role.ENLACE
        )
        self.consulta = user_model.objects.create_user(
            email="consulta@example.com", password="x", role=user_model.Role.CONSULTA
        )

    def _entrar(self, user):
        self.client.force_login(user)
        session = self.client.session
        session[SESSION_KEY] = self.compania.pk
        session.save()

    def _datos(self, **extra):
        datos = {
            "apellidos_nombres": "Ríos Carlos",
            "cedula": "1234567",
            "grado": "",
            "compania": self.compania.pk,
            "peloton": self.peloton.pk,
        }
        datos.update(extra)
        return datos

    def test_enlace_crea_soldado(self):
        """#43 AC-1 — el enlace abre el formulario y crea un soldado válido."""
        self._entrar(self.enlace)
        url = reverse("inventory:soldado_crear")

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Añadir soldado")

        response = self.client.post(url, self._datos())
        self.assertRedirects(response, reverse("inventory:soldado_list"))
        soldado = Soldado.objects.get(cedula="1234567")
        self.assertEqual(soldado.apellidos_nombres, "Ríos Carlos")
        self.assertEqual(soldado.peloton, self.peloton)

    def test_enlace_ve_boton_anadir(self):
        """#43 AC-2 — "+ Añadir" en /soldados/ para el enlace."""
        self._entrar(self.enlace)
        response = self.client.get(reverse("inventory:soldado_list"))
        self.assertContains(response, "+ Añadir")
        self.assertContains(response, reverse("inventory:soldado_crear"))

    def test_enlace_misma_validacion(self):
        """#43 AC-3 — cédula vacía/repetida/con letras y pelotón ajeno se rechazan."""
        self._entrar(self.enlace)
        url = reverse("inventory:soldado_crear")
        invalidos = {
            "vacía": self._datos(cedula=""),
            "repetida": self._datos(cedula="999"),
            "letras": self._datos(cedula="12AB34"),
            "pelotón ajeno": self._datos(peloton=self.peloton_otra.pk),
        }
        for caso, datos in invalidos.items():
            with self.subTest(caso=caso):
                response = self.client.post(url, datos)
                self.assertEqual(response.status_code, 200)
        self.assertEqual(Soldado.objects.count(), 1)

    def test_enlace_no_edita_ni_borra(self):
        """#43 AC-4 — editar/borrar siguen en 403 y sin enlaces para el enlace."""
        self._entrar(self.enlace)
        editar = reverse("inventory:soldado_editar", args=[self.existente.pk])
        borrar = reverse("inventory:soldado_borrar", args=[self.existente.pk])
        self.assertEqual(self.client.get(editar).status_code, 403)
        self.assertEqual(self.client.post(editar, self._datos()).status_code, 403)
        self.assertEqual(self.client.get(borrar).status_code, 403)
        self.assertEqual(self.client.post(borrar).status_code, 403)
        self.assertTrue(Soldado.objects.filter(pk=self.existente.pk, cedula="999").exists())

        lista = self.client.get(reverse("inventory:soldado_list"))
        ficha = self.client.get(reverse("inventory:soldado_detalle", args=[self.existente.pk]))
        for response in (lista, ficha):
            self.assertNotContains(response, editar)
            self.assertNotContains(response, borrar)

    def test_consulta_no_crea_soldados(self):
        """#43 AC-5 — consulta: 403 en /soldados/nuevo/ y sin "+ Añadir"."""
        self._entrar(self.consulta)
        url = reverse("inventory:soldado_crear")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, self._datos()).status_code, 403)
        self.assertEqual(Soldado.objects.count(), 1)
        response = self.client.get(reverse("inventory:soldado_list"))
        self.assertNotContains(response, "+ Añadir")
        self.assertNotContains(response, url)

    def test_enlace_no_crea_otros_datos_maestros(self):
        """#43 AC-6 — el resto de datos maestros sigue vedado al enlace."""
        self._entrar(self.enlace)
        for url_name in (
            "inventory:compania_crear",
            "inventory:deposito_crear",
            "inventory:tipoarmamento_crear",
            "inventory:peloton_crear",
            "inventory:campopersonalizado_crear",
            "inventory:armamento_crear",
        ):
            with self.subTest(url_name=url_name):
                self.assertEqual(self.client.get(reverse(url_name)).status_code, 403)
