"""Issue #38 (RF-28, RF-29): module access and the Log de Inteligencia.

Every test carries the acceptance criterion it covers (`#38 AC-k`) so the
automatic QA (/probar-dev) can find the evidence.
"""
import importlib
import os
from io import BytesIO

from django.contrib.auth import authenticate, get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import URLPattern, reverse
from django.urls.converters import IntConverter
from PIL import Image, ImageFilter

from apps.inventory.models import Compania, Unidad
from apps.inventory.views import SESSION_KEY

from .models import Paso, Persona

User = get_user_model()

_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
_LISTA = ["admin@example.com", "enlace@example.com", "siga@example.com"]


def _jpeg(ancho=800, alto=600, color=(120, 90, 60)):
    buffer = BytesIO()
    Image.new("RGB", (ancho, alto), color).save(buffer, format="JPEG")
    return SimpleUploadedFile("foto.jpg", buffer.getvalue(), content_type="image/jpeg")


def _bmp_pesado():
    """~4.5 MB uncompressed image of blurred noise: realistic enough that the
    JPEG it becomes has real content, but far over 1 MB as uploaded."""
    ruido = Image.frombytes("RGB", (1500, 1000), os.urandom(1500 * 1000 * 3))
    ruido = ruido.filter(ImageFilter.GaussianBlur(3))
    buffer = BytesIO()
    ruido.save(buffer, format="BMP")
    return SimpleUploadedFile("foto.bmp", buffer.getvalue(), content_type="image/bmp")


def _rutas(modulo_urls, namespace):
    """Every named route of a urls module, reversed with dummy arguments."""
    urls = []
    for patron in importlib.import_module(modulo_urls).urlpatterns:
        if not isinstance(patron, URLPattern) or not patron.name:
            continue
        kwargs = {
            nombre: 1 if isinstance(conv, IntConverter) else "1"
            for nombre, conv in patron.pattern.converters.items()
        }
        urls.append((patron.name, reverse(f"{namespace}:{patron.name}", kwargs=kwargs)))
    return urls


class _Base(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com", password="clave-larga-1", role=User.Role.ADMIN
        )
        self.siga = User.objects.create_user(
            email="siga@example.com", password="clave-larga-1", role=User.Role.ENLACE,
            modulos=User.Modulos.SIGA,
        )
        self.intel = User.objects.create_user(
            email="intel@example.com", password="clave-larga-1", role=User.Role.ENLACE,
            modulos=User.Modulos.INTELIGENCIA,
        )
        self.ambos = User.objects.create_user(
            email="enlace@example.com", password="clave-larga-1", role=User.Role.ENLACE,
            modulos=User.Modulos.AMBOS,
        )
        unidad = Unidad.objects.create(nombre="Batallón de Prueba")
        self.compania = Compania.objects.create(unidad=unidad, nombre="Alcatraz")

    def _login(self, user, con_compania=False):
        self.client.force_login(user)
        if con_compania:
            session = self.client.session
            session[SESSION_KEY] = self.compania.pk
            session.save()

    def _persona(self, cedula="1012345678", nombres="Pedro Gómez", pasos=0):
        persona = Persona.objects.create(
            cedula=cedula, nombres=nombres, celular="3001234567",
            foto=_jpeg(), creado_por=self.admin,
        )
        for i in range(pasos):
            Paso.objects.create(
                persona=persona, procedencia=f"Origen {i}", destino=f"Destino {i}",
                usuario=self.admin,
            )
        return persona


# ---------------------------------------------------------------- RF-28 ----

@override_settings(STORAGES=_STORAGES, AUTHORIZED_EMAILS=_LISTA)
class AccesoPorModuloTests(_Base):
    def test_formulario_usuario_tiene_modulos_y_admin_siempre_ambos(self):
        """#38 AC-1 — campo Módulos en crear/editar usuario; un ADMIN queda siempre en Ambos."""
        self._login(self.admin, con_compania=True)
        response = self.client.get(reverse("accounts:usuario_crear"))
        self.assertContains(response, 'name="modulos"')
        for valor, etiqueta in User.Modulos.choices:
            self.assertContains(response, f'value="{valor}"')
            self.assertContains(response, etiqueta)
        response = self.client.post(
            reverse("accounts:usuario_crear"),
            {
                "email": "nuevo@example.com", "first_name": "", "last_name": "",
                "role": User.Role.ADMIN, "modulos": User.Modulos.SIGA,
                "password": "clave-larga-1", "password_confirmar": "clave-larga-1",
            },
        )
        self.assertRedirects(response, reverse("accounts:usuario_list"))
        self.assertEqual(User.objects.get(email="nuevo@example.com").modulos, "AMBOS")

        response = self.client.post(
            reverse("accounts:usuario_editar", args=[self.siga.pk]),
            {
                "email": self.siga.email, "first_name": "", "last_name": "",
                "role": User.Role.ENLACE, "modulos": User.Modulos.INTELIGENCIA,
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("accounts:usuario_list"))
        self.siga.refresh_from_db()
        self.assertEqual(self.siga.modulos, "INTELIGENCIA")
        self.assertContains(
            self.client.get(reverse("accounts:usuario_editar", args=[self.siga.pk])),
            'name="modulos"',
        )

    def test_admin_en_el_modelo_siempre_ambos(self):
        """#38 AC-1 — User.save() fuerza Ambos para el rol ADMIN."""
        self.admin.modulos = User.Modulos.SIGA
        self.admin.save()
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.modulos, User.Modulos.AMBOS)
        self.assertTrue(self.admin.tiene_siga and self.admin.tiene_inteligencia)

    def _login_post(self, correo):
        return self.client.post(
            reverse("accounts:login"), {"username": correo, "password": "clave-larga-1"}
        )

    def test_usuario_con_ambos_llega_a_elegir_modulo(self):
        """#38 AC-2 — con Ambos el login lleva a /modulo/, que ofrece los dos módulos."""
        response = self._login_post("enlace@example.com")
        self.assertRedirects(response, "/modulo/", fetch_redirect_response=False)
        response = self.client.get("/modulo/")
        self.assertContains(response, "SIGA")
        self.assertContains(response, "Log de Inteligencia")
        self.assertContains(response, f'href="{reverse("inventory:armamento_list")}"')
        self.assertContains(response, f'href="{reverse("inteligencia:paso_list")}"')
        # Choosing Inteligencia lands on its home; choosing SIGA starts the
        # usual compañía flow.
        self.assertEqual(self.client.get(reverse("inteligencia:paso_list")).status_code, 200)
        response = self.client.get(reverse("inventory:armamento_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/compania/", response["Location"])

    def test_admin_tambien_elige_modulo(self):
        """#38 AC-2 — el administrador (Ambos) también llega a /modulo/."""
        self.assertRedirects(
            self._login_post("admin@example.com"), "/modulo/", fetch_redirect_response=False
        )

    def test_un_solo_modulo_va_directo(self):
        """#38 AC-3 — solo SIGA va al flujo de inventario; solo Inteligencia a /inteligencia/
        y nunca pasa por /compania/."""
        response = self._login_post("siga@example.com")
        self.assertRedirects(
            response, reverse("inventory:armamento_list"), fetch_redirect_response=False
        )
        self.client.logout()

        response = self._login_post("intel@example.com")
        self.assertRedirects(response, "/inteligencia/", fetch_redirect_response=False)
        response = self.client.get("/inteligencia/")
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("accounts:cuenta"))
        self.assertEqual(response.status_code, 200)  # no compañía redirect
        response = self.client.get("/")
        self.assertRedirects(response, "/inteligencia/", fetch_redirect_response=False)

    def test_aislamiento_total_de_rutas(self):
        """#38 AC-4 — solo SIGA: 403 en todo /inteligencia/ y /modulo/; solo Inteligencia: 403 en
        todas las rutas de SIGA (inventario, datos maestros, usuarios, respaldo)."""
        persona = self._persona()
        rutas_intel = _rutas("apps.inteligencia.urls", "inteligencia")
        self.assertGreaterEqual(len(rutas_intel), 5)
        self._login(self.siga, con_compania=True)
        for nombre, url in rutas_intel:
            url = url.replace("/1/", f"/{persona.pk}/")
            with self.subTest(usuario="siga", ruta=nombre):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertEqual(self.client.get("/modulo/").status_code, 403)

        rutas_siga = _rutas("apps.inventory.urls", "inventory")
        rutas_siga += [
            r for r in _rutas("apps.accounts.urls", "accounts") if r[0].startswith("usuario_")
        ]
        self.assertGreater(len(rutas_siga), 40)
        self._login(self.intel)
        for nombre, url in rutas_siga:
            with self.subTest(usuario="intel", ruta=nombre):
                response = self.client.get(url)
                if url == "/":
                    self.assertRedirects(response, "/inteligencia/", fetch_redirect_response=False)
                else:
                    self.assertEqual(response.status_code, 403)
                self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertEqual(self.client.get("/modulo/").status_code, 403)

    def test_html_sin_rastros_del_otro_modulo(self):
        """#38 AC-5 — el selector de módulo solo para Ambos; un usuario de un solo módulo no ve
        enlaces ni textos del otro."""
        self._login(self.siga, con_compania=True)
        for url in [reverse("inventory:armamento_list"), reverse("accounts:cuenta")]:
            html = self.client.get(url).content.decode()
            self.assertNotIn("Inteligencia", html)
            self.assertNotIn("/inteligencia/", html)
            self.assertNotIn("/modulo/", html)

        self._login(self.intel)
        for url in [reverse("inteligencia:paso_list"), reverse("inteligencia:paso_registrar"),
                    reverse("accounts:cuenta")]:
            html = self.client.get(url).content.decode()
            for texto in ["Inventario", "Consumo", "Compañía", "Soldados", "Movimientos",
                          "/compania/", "/modulo/", "Alcatraz"]:
                self.assertNotIn(texto, html, msg=f"{texto!r} en {url}")

        self._login(self.ambos, con_compania=True)
        html = self.client.get(reverse("inventory:armamento_list")).content.decode()
        self.assertIn('href="/modulo/"', html)
        html = self.client.get(reverse("inteligencia:paso_list")).content.decode()
        self.assertIn('href="/modulo/"', html)
        self.assertNotIn("Compañía · Depósito", html)

    def test_solo_inteligencia_fuera_de_la_lista_entra(self):
        """#38 AC-6 — solo Inteligencia entra sin estar en la lista; un ENLACE con Ambos fuera de
        la lista sigue rechazado."""
        self.assertEqual(
            authenticate(username="intel@example.com", password="clave-larga-1"), self.intel
        )
        fuera = User.objects.create_user(
            email="fuera@example.com", password="clave-larga-1", role=User.Role.ENLACE,
            modulos=User.Modulos.AMBOS,
        )
        self.assertIsNone(authenticate(username=fuera.email, password="clave-larga-1"))
        fuera.modulos = User.Modulos.SIGA
        fuera.save()
        self.assertIsNone(authenticate(username=fuera.email, password="clave-larga-1"))
        self.intel.is_active = False
        self.intel.save()
        self.assertIsNone(authenticate(username="intel@example.com", password="clave-larga-1"))


class MigracionModulosTests(TestCase):
    def test_migracion_de_datos(self):
        """#38 AC-7 — la migración deja SIGA a los no-ADMIN y Ambos a los ADMIN."""
        from django.apps import apps as django_apps

        modulo = importlib.import_module("apps.accounts.migrations.0004_user_modulos_datos")
        enlace = User.objects.create_user(email="e@example.com", role=User.Role.ENLACE)
        consulta = User.objects.create_user(email="c@example.com", role=User.Role.CONSULTA)
        admin = User.objects.create_user(email="a@example.com", role=User.Role.ADMIN)
        User.objects.update(modulos="INTELIGENCIA")  # simulate a pre-migration state
        modulo.asignar_modulos(django_apps, None)
        for usuario, esperado in [(enlace, "SIGA"), (consulta, "SIGA"), (admin, "AMBOS")]:
            usuario.refresh_from_db()
            self.assertEqual(usuario.modulos, esperado)
            self.assertTrue(usuario.tiene_siga)


# ---------------------------------------------------------------- RF-29 ----

@override_settings(STORAGES=_STORAGES, AUTHORIZED_EMAILS=_LISTA)
class LogInteligenciaTests(_Base):
    def setUp(self):
        super().setUp()
        self._login(self.intel)
        self.url = reverse("inteligencia:paso_registrar")

    def test_cedula_nueva_pide_todo_y_crea_persona_y_paso(self):
        """#38 AC-8 — cédula nueva: exige nombres, celular, procedencia, destino y foto; crea 1
        Persona y 1 Paso con fecha del servidor y el usuario."""
        response = self.client.get(self.url, {"cedula": "1.012.345 678"})
        for campo in ["nombres", "celular", "foto", "procedencia", "destino"]:
            self.assertContains(response, f'name="{campo}"')

        response = self.client.post(self.url, {"cedula": "1012345678"})
        self.assertEqual(response.status_code, 200)
        for campo in ["nombres", "celular", "foto", "procedencia", "destino"]:
            self.assertTrue(response.context["persona_form"].errors.get(campo)
                            or response.context["paso_form"].errors.get(campo), campo)
        self.assertEqual(Persona.objects.count(), 0)

        response = self.client.post(
            self.url,
            {
                "cedula": "1.012.345 678", "nombres": "  Pedro   Gómez ", "celular": "300 123 4567",
                "procedencia": "Villavicencio", "destino": "Apiay", "foto": _jpeg(),
            },
        )
        persona = Persona.objects.get()
        self.assertRedirects(response, reverse("inteligencia:persona_detalle", args=[persona.pk]))
        self.assertEqual(persona.cedula, "1012345678")
        self.assertEqual(persona.nombres, "Pedro Gómez")
        self.assertEqual(persona.celular, "3001234567")
        self.assertEqual(persona.creado_por, self.intel)
        paso = Paso.objects.get()
        self.assertEqual((paso.persona, paso.usuario), (persona, self.intel))
        self.assertEqual((paso.procedencia, paso.destino), ("Villavicencio", "Apiay"))
        self.assertIsNotNone(paso.fecha_hora)

    def test_cedula_invalida(self):
        """#38 AC-8 — la cédula solo admite dígitos."""
        response = self.client.get(self.url, {"cedula": "12AB"})
        self.assertContains(response, "La cédula solo admite dígitos.")
        self.assertNotContains(response, 'name="procedencia"')

    def test_cedula_existente_solo_pide_procedencia_y_destino(self):
        """#38 AC-9 — cédula ya registrada: muestra foto, nombres y celular, pide solo procedencia
        y destino precargados del último paso; crea 1 Paso y ninguna Persona."""
        persona = self._persona(pasos=2)
        response = self.client.get(self.url, {"cedula": persona.cedula})
        self.assertContains(response, persona.nombres)
        self.assertContains(response, persona.celular)
        self.assertContains(response, reverse("inteligencia:persona_foto", args=[persona.pk]))
        self.assertNotContains(response, 'name="nombres"')
        self.assertNotContains(response, 'name="foto"')
        self.assertNotContains(response, 'name="celular"')
        self.assertContains(response, 'value="Origen 1"')
        self.assertContains(response, 'value="Destino 1"')

        response = self.client.post(
            self.url,
            {"cedula": persona.cedula, "procedencia": "Puerto López", "destino": "Caruru",
             "nombres": "Otro Nombre"},
        )
        self.assertRedirects(response, reverse("inteligencia:persona_detalle", args=[persona.pk]))
        self.assertEqual(Persona.objects.count(), 1)
        self.assertEqual(persona.pasos.count(), 3)
        persona.refresh_from_db()
        self.assertEqual(persona.nombres, "Pedro Gómez")
        self.assertEqual(persona.ultimo_paso.destino, "Caruru")

    def test_fecha_y_usuario_no_son_editables(self):
        """#38 AC-10 — fecha/hora y usuario no son campos; si llegan en el POST se ignoran."""
        persona = self._persona()
        response = self.client.get(self.url, {"cedula": persona.cedula})
        self.assertNotContains(response, 'name="fecha_hora"')
        self.assertNotContains(response, 'name="usuario"')
        self.client.post(
            self.url,
            {"cedula": persona.cedula, "procedencia": "A", "destino": "B",
             "fecha_hora": "2001-01-01 00:00", "usuario": self.admin.pk},
        )
        paso = persona.pasos.get()
        self.assertEqual(paso.usuario, self.intel)
        self.assertGreater(paso.fecha_hora.year, 2001)

    def _paso(self, persona, cuando, procedencia="A", destino="B"):
        paso = Paso.objects.create(
            persona=persona, procedencia=procedencia, destino=destino, usuario=self.intel
        )
        Paso.objects.filter(pk=paso.pk).update(fecha_hora=cuando)
        return paso

    def _lista(self, **params):
        return self.client.get(reverse("inteligencia:paso_list"), params)

    def test_log_agrupa_una_fila_por_persona(self):
        """#40 AC-1 — /inteligencia/ muestra una sola tarjeta por persona aunque tenga varios
        pasos: una persona con 3 pasos aparece una vez, con "3 ingresos" (#46). (Reemplaza la
        lista por paso de #38 AC-11.)"""
        self._persona(pasos=3)
        response = self._lista()
        self.assertEqual(response.context["total"], 1)
        self.assertContains(response, 'class="siga-card siga-intel-persona-fila"', count=1)
        self.assertContains(response, "<strong>Pedro Gómez</strong>", count=1)
        self.assertContains(response, "3 ingresos")

    def test_log_ordena_por_ultimo_paso(self):
        """#40 AC-2 — las personas salen por la fecha de su último paso, la más reciente
        primero; si B vuelve a pasar, B queda primero."""
        ana = self._persona(cedula="52000111", nombres="Ana Martínez")
        beto = self._persona(cedula="52000222", nombres="Beto Ruiz")
        self._paso(ana, "2026-03-01T08:00:00-05:00")
        self._paso(ana, "2026-03-03T08:00:00-05:00")
        self._paso(beto, "2026-03-02T08:00:00-05:00")
        self.assertEqual(list(self._lista().context["personas"]), [ana, beto])
        self._paso(beto, "2026-03-04T08:00:00-05:00")
        self.assertEqual(list(self._lista().context["personas"]), [beto, ana])

    def test_log_tarjeta_muestra_ultimo_paso_y_enlaza_a_la_ficha(self):
        """#40 AC-3 y AC-4 — la tarjeta muestra número, nombres, cédula, fecha/hora y
        procedencia → destino del último paso y el conteo, y enlaza a la ficha."""
        ana = self._persona(cedula="52000111", nombres="Ana Martínez")
        beto = self._persona(cedula="52000222", nombres="Beto Ruiz")
        self._paso(ana, "2026-03-01T08:00:00-05:00", "Granada", "Apiay")
        self._paso(ana, "2026-03-05T09:30:00-05:00", "Puerto López", "Caruru")
        self._paso(beto, "2026-03-02T08:00:00-05:00")
        html = self._lista().content.decode()
        for texto in ["Ana Martínez", "C.C. 52000111", "05/03/2026 09:30",
                      "Puerto López → Caruru", "2 ingresos", "1 ingreso<",
                      'siga-pick-item__num">1<', 'siga-pick-item__num">2<',
                      f'href="{reverse("inteligencia:persona_detalle", args=[ana.pk])}"',
                      f'href="{reverse("inteligencia:persona_detalle", args=[beto.pk])}"']:
            self.assertIn(texto, html)
        self.assertNotIn("Granada → Apiay", html)

    def test_log_numeracion_continua_entre_paginas(self):
        """#40 AC-3 — el número de fila sigue entre páginas (100 por página)."""
        for i in range(101):
            self._paso(self._persona(cedula=f"7000{i:04d}", nombres=f"Persona {i}"),
                       f"2026-02-01T08:{i % 60:02d}:00-05:00")
        response = self._lista(page=2)
        self.assertEqual(len(response.context["personas"]), 1)
        self.assertContains(response, 'siga-pick-item__num">101<')

    def test_log_busca_y_filtra_personas(self):
        """#40 AC-5 — ?q= por cédula o nombre (sin tildes ni mayúsculas) devuelve personas;
        ?desde=/?hasta= deja solo personas con pasos en el rango, y el último paso, el orden y
        el conteo usan solo esos pasos. El subtítulo dice "N personas"."""
        ana = self._persona(cedula="52000111", nombres="Ana Martínez")
        beto = self._persona(cedula="52000222", nombres="Beto Ruiz")
        self._paso(ana, "2026-01-15T10:00:00-05:00", "Granada", "Apiay")
        self._paso(ana, "2026-02-20T10:00:00-05:00", "Puerto López", "Caruru")
        self._paso(beto, "2026-01-16T10:00:00-05:00")
        self._paso(beto, "2026-01-16T11:00:00-05:00")

        response = self._lista()
        self.assertContains(response, "2 personas")
        for q in ["martinez", "MARTÍNEZ", "52.000.111", "52000111"]:
            with self.subTest(q=q):
                self.assertEqual(list(self._lista(q=q).context["personas"]), [ana])

        response = self._lista(desde="2026-01-15", hasta="2026-01-31")
        personas = list(response.context["personas"])
        self.assertEqual(personas, [beto, ana])
        self.assertEqual(personas[1].num_pasos, 1)
        self.assertEqual(personas[1].ultimo_en_rango.destino, "Apiay")
        self.assertContains(response, "2 personas")
        self.assertContains(response, "Granada → Apiay")
        self.assertNotContains(response, "Puerto López")

        response = self._lista(desde="2026-02-01")
        self.assertEqual(list(response.context["personas"]), [ana])
        self.assertContains(response, "1 persona ·")

    def test_log_persona_sin_pasos_no_aparece(self):
        """#40 AC-6 — una persona sin pasos no aparece en la lista."""
        self._persona(cedula="52000111", nombres="Ana Martínez")
        response = self._lista()
        self.assertEqual(response.context["total"], 0)
        self.assertNotContains(response, "Ana Martínez")

    def test_log_tarjeta_con_foto_miniatura(self):
        """#40 AC-8 — cada tarjeta muestra la foto miniatura de la persona (44 px, carga
        diferida), servida por la vista autenticada y nunca por la URL del almacenamiento."""
        ana = self._persona(cedula="52000111", nombres="Ana Martínez", pasos=1)
        beto = self._persona(cedula="52000222", nombres="Beto Ruiz", pasos=2)
        html = self._lista().content.decode()
        self.assertEqual(html.count('class="siga-intel-foto siga-intel-foto--sm"'), 2)
        for persona in (ana, beto):
            self.assertIn(f'src="{persona.foto_url}"', html)
            self.assertNotIn(persona.foto.name, html)
        self.assertEqual(html.count('loading="lazy"'), 2)
        self.assertEqual(self.client.get(ana.foto_url).status_code, 200)

    def test_log_agrupado_respeta_aislamiento(self):
        """#40 AC-7 — la lista agrupada sigue aislada: un usuario solo SIGA recibe 403 y la
        página, con datos, no tiene texto ni enlaces de SIGA."""
        self._persona(pasos=2)
        html = self._lista().content.decode()
        for texto in ["Inventario", "Consumo", "Compañía", "Soldados", "Movimientos",
                      "/compania/", "/modulo/", "Alcatraz"]:
            self.assertNotIn(texto, html)
        self._login(self.siga, con_compania=True)
        self.assertEqual(self._lista().status_code, 403)

    def test_ficha_muestra_todos_los_pasos(self):
        """#38 AC-12 — la ficha muestra foto, datos y todos los pasos (3 pasos → 3 filas)."""
        persona = self._persona(pasos=3)
        response = self.client.get(reverse("inteligencia:persona_detalle", args=[persona.pk]))
        self.assertContains(response, persona.nombres)
        self.assertContains(response, persona.cedula)
        self.assertContains(response, persona.celular)
        self.assertContains(response, reverse("inteligencia:persona_foto", args=[persona.pk]))
        self.assertContains(response, 'class="siga-card siga-intel-paso"', count=3)
        pasos = list(response.context["pasos"])
        self.assertEqual(pasos, sorted(pasos, key=lambda p: (p.fecha_hora, p.pk), reverse=True))

    def test_pasos_no_se_editan_y_solo_admin_corrige_persona(self):
        """#38 AC-13 — no hay rutas para editar/borrar pasos; ADMIN edita nombres, celular y foto
        (no la cédula); un usuario de Inteligencia no ADMIN recibe 403."""
        persona = self._persona(pasos=1)
        paso = persona.pasos.get()
        for url in [
            f"/inteligencia/pasos/{paso.pk}/editar/",
            f"/inteligencia/pasos/{paso.pk}/borrar/",
            f"/inteligencia/personas/{persona.pk}/borrar/",
        ]:
            self.assertIn(self.client.post(url).status_code, (404, 405))

        url = reverse("inteligencia:persona_editar", args=[persona.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {}).status_code, 403)

        self._login(self.admin)
        foto_anterior = persona.foto.name
        response = self.client.get(url)
        self.assertNotContains(response, 'name="cedula"')
        response = self.client.post(
            url,
            {"nombres": "Pedro A. Gómez", "celular": "3109998877", "cedula": "999",
             "foto": _jpeg(color=(10, 200, 10))},
        )
        self.assertRedirects(response, reverse("inteligencia:persona_detalle", args=[persona.pk]))
        persona.refresh_from_db()
        self.assertEqual(persona.nombres, "Pedro A. Gómez")
        self.assertEqual(persona.celular, "3109998877")
        self.assertEqual(persona.cedula, "1012345678")
        self.assertNotEqual(persona.foto.name, foto_anterior)
        self.assertFalse(default_storage.exists(foto_anterior))

        # Without a new photo the current one is kept.
        foto_actual = persona.foto.name
        self.client.post(url, {"nombres": "Pedro Gómez", "celular": "3109998877"})
        persona.refresh_from_db()
        self.assertEqual(persona.foto.name, foto_actual)
        self.assertEqual(persona.pasos.count(), 1)

    def test_foto_nueva_cambia_la_url_para_no_mostrar_cache(self):
        """#38 AC-13 — al cambiar la foto en Editar persona, la ficha apunta a una URL de foto
        nueva (versionada), así el navegador no sigue mostrando la foto vieja en caché."""
        persona = self._persona()
        url_anterior = persona.foto_url
        detalle = reverse("inteligencia:persona_detalle", args=[persona.pk])
        self.assertContains(self.client.get(detalle), url_anterior)

        self._login(self.admin)
        captura = _jpeg(color=(200, 30, 30))
        captura.name = "camara.jpg"
        self.client.post(
            reverse("inteligencia:persona_editar", args=[persona.pk]),
            {"nombres": persona.nombres, "celular": persona.celular, "foto": captura},
        )
        persona.refresh_from_db()
        self.assertNotEqual(persona.foto_url, url_anterior)
        html = self.client.get(detalle).content.decode()
        self.assertIn(persona.foto_url, html)
        self.assertNotIn(url_anterior, html)
        imagen = Image.open(BytesIO(self.client.get(persona.foto_url).getvalue()))
        self.assertGreater(imagen.getpixel((10, 10))[0], 150)  # the new red photo

    def test_foto_se_comprime_y_se_valida(self):
        """#38 AC-14 — foto >1 MB o >1280 px queda ≤1280 px, JPEG y ≤~300 KB; no-imagen o >10 MB
        se rechazan con mensaje en español."""
        for nombre, archivo in [("grande", _jpeg(4000, 3000)), ("pesada", _bmp_pesado())]:
            with self.subTest(nombre):
                if nombre == "pesada":
                    self.assertGreater(archivo.size, 1024 * 1024)
                cedula = "111" if nombre == "grande" else "222"
                self.client.post(
                    self.url,
                    {"cedula": cedula, "nombres": "Foto Prueba", "celular": "3001112233",
                     "procedencia": "A", "destino": "B", "foto": archivo},
                )
                persona = Persona.objects.get(cedula=cedula)
                contenido = persona.foto.open("rb").read()
                self.assertLessEqual(len(contenido), 300 * 1024)
                imagen = Image.open(BytesIO(contenido))
                self.assertEqual(imagen.format, "JPEG")
                self.assertLessEqual(max(imagen.size), 1280)
                self.assertTrue(persona.foto.name.endswith(".jpg"))
                self.assertNotIn(cedula, persona.foto.name)

        texto = SimpleUploadedFile("nota.txt", b"esto no es una foto", content_type="text/plain")
        response = self.client.post(
            self.url,
            {"cedula": "333", "nombres": "X", "celular": "3001112233",
             "procedencia": "A", "destino": "B", "foto": texto},
        )
        self.assertContains(response, "El archivo no es una imagen válida")
        enorme = SimpleUploadedFile("enorme.jpg", b"\0" * (10 * 1024 * 1024 + 1))
        response = self.client.post(
            self.url,
            {"cedula": "333", "nombres": "X", "celular": "3001112233",
             "procedencia": "A", "destino": "B", "foto": enorme},
        )
        self.assertContains(response, "La foto pesa más de 10 MB")
        self.assertFalse(Persona.objects.filter(cedula="333").exists())

    def test_foto_solo_por_vista_con_permiso(self):
        """#38 AC-15 — la foto se sirve por una vista de Django: anónimo → login, solo SIGA → 403,
        con el módulo → la imagen; el storage no da URL pública sin firma."""
        persona = self._persona()
        url = reverse("inteligencia:persona_foto", args=[persona.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("private", response["Cache-Control"])
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\xff\xd8"))

        self.client.logout()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

        self._login(self.siga, con_compania=True)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_bucket_privado_en_settings(self):
        """#38 AC-15 — con bucket configurado, el storage es S3 privado y con URLs firmadas."""
        import config.settings as ajustes

        entorno = {
            "AWS_S3_BUCKET_NAME": "siga-fotos", "AWS_ENDPOINT_URL": "https://example.com",
            "AWS_DEFAULT_REGION": "auto", "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s",
        }
        anterior = {k: os.environ.get(k) for k in entorno}
        os.environ.update(entorno)
        try:
            importlib.reload(ajustes)
            opciones = ajustes.STORAGES["default"]["OPTIONS"]
            self.assertEqual(
                ajustes.STORAGES["default"]["BACKEND"], "storages.backends.s3.S3Storage"
            )
            self.assertIsNone(opciones["default_acl"])
            self.assertTrue(opciones["querystring_auth"])
            self.assertEqual(opciones["bucket_name"], "siga-fotos")
        finally:
            for clave, valor in anterior.items():
                if valor is None:
                    os.environ.pop(clave, None)
                else:
                    os.environ[clave] = valor
            importlib.reload(ajustes)
        self.assertEqual(
            ajustes.STORAGES["default"]["BACKEND"], "django.core.files.storage.FileSystemStorage"
        )

    def test_navegacion_movil_propia_y_pwa(self):
        """#38 AC-17 — navegación inferior propia (Registrar · Log) y el manifest/SW siguen
        presentes."""
        response = self.client.get(reverse("inteligencia:paso_list"))
        html = response.content.decode()
        self.assertIn('class="siga-bottom-nav"', html)
        inicio = html.index('class="siga-bottom-nav"')
        nav = html[inicio:html.index("</nav>", inicio)]
        self.assertEqual(nav.count("<a "), 2)
        self.assertIn(reverse("inteligencia:paso_registrar"), nav)
        self.assertIn(reverse("inteligencia:paso_list"), nav)
        self.assertIn('rel="manifest"', html)
        self.assertIn('register("/sw.js")', html)
        self.assertEqual(self.client.get("/manifest.json").status_code, 200)
        self.assertEqual(self.client.get("/sw.js").status_code, 200)
        response = self.client.get(self.url, {"cedula": "999888"})
        self.assertContains(response, 'enctype="multipart/form-data"')

    def test_foto_por_archivo_o_camara(self):
        """#38 AC-18 — el campo Foto ofrece "Subir archivo" (input de archivo, sin `capture`
        para no ocultar la galería) y "Tomar foto" con la cámara/webcam vía getUserMedia, que
        deja la captura en el mismo input `foto`. Igual en Registrar y en Editar persona."""
        persona = self._persona()
        self._login(self.admin)
        for url in [
            f"{self.url}?cedula=999888",
            reverse("inteligencia:persona_editar", args=[persona.pk]),
        ]:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertEqual(html.count('name="foto"'), 1)
                self.assertIn('accept="image/*"', html)
                self.assertNotIn("capture=", html)
                self.assertIn("Subir archivo", html)
                self.assertIn("Tomar foto", html)
                self.assertIn("data-foto-abrir", html)
                self.assertIn("getUserMedia", html)
                self.assertIn("DataTransfer", html)
                self.assertIn("window.isSecureContext", html)

        # A camera capture arrives as an ordinary JPEG upload named camara.jpg.
        self._login(self.intel)
        captura = _jpeg(1280, 960)
        captura.name = "camara.jpg"
        response = self.client.post(
            self.url,
            {"cedula": "999888", "nombres": "Desde Cámara", "celular": "3001112233",
             "procedencia": "A", "destino": "B", "foto": captura},
        )
        nueva = Persona.objects.get(cedula="999888")
        self.assertRedirects(response, reverse("inteligencia:persona_detalle", args=[nueva.pk]))
        self.assertTrue(nueva.foto.name.endswith(".jpg"))
