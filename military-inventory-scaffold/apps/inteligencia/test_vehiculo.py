"""Issue #46: the vehicle of each ingreso (tipo, placa, foto) and the
"Paso" -> "Ingreso" rename in the Log de Inteligencia.

Every test carries the acceptance criterion it covers (`#46 AC-k`) so the
automatic QA (/probar-dev) can find the evidence.
"""
import re
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from apps.inventory.respaldo import APPS_MIGRACIONES, MODELOS_RESPALDO

from .models import Paso, Persona, TipoVehiculo
from .tests import _LISTA, _STORAGES, _Base, _jpeg

CAMPOS_VEHICULO = ["tipo_vehiculo", "placa", "foto_vehiculo"]


def _jpeg_con_exif(ancho=2400, alto=1800):
    imagen = Image.new("RGB", (ancho, alto), (30, 120, 60))
    exif = Image.Exif()
    exif[0x010F] = "MarcaCamara"  # Make
    buffer = BytesIO()
    imagen.save(buffer, format="JPEG", exif=exif.tobytes())
    return SimpleUploadedFile("vehiculo.jpg", buffer.getvalue(), content_type="image/jpeg")


@override_settings(STORAGES=_STORAGES, AUTHORIZED_EMAILS=_LISTA)
class VehiculoIngresoTests(_Base):
    def setUp(self):
        super().setUp()
        self._login(self.intel)
        self.url = reverse("inteligencia:paso_registrar")
        self.persona = self._persona(pasos=1)

    def _ingreso(self, **extra):
        datos = {"cedula": self.persona.cedula, "procedencia": "Granada", "destino": "Apiay"}
        datos.update(extra)
        return self.client.post(self.url, datos)

    def test_formulario_tiene_campos_de_vehiculo_opcionales(self):
        """#46 AC-1 — persona nueva y existente: el formulario trae tipo_vehiculo, placa y
        foto_vehiculo (con Tomar foto / Subir archivo), ninguno obligatorio."""
        for cedula in [self.persona.cedula, "99887766"]:
            response = self.client.get(self.url, {"cedula": cedula})
            html = response.content.decode()
            for campo in CAMPOS_VEHICULO:
                self.assertIn(f'name="{campo}"', html, (cedula, campo))
                etiqueta = re.search(rf'<input[^>]*name="{campo}"[^>]*>', html).group(0)
                self.assertNotIn("required", etiqueta, (cedula, campo))
            self.assertIn("Vehículo (opcional)", html)
            self.assertIn("Foto del vehículo (opcional)", html)
            fotos = 1 if cedula == self.persona.cedula else 2  # nueva: persona + vehículo
            self.assertEqual(html.count("data-foto-abrir hidden"), fotos)
            self.assertIn("Subir archivo", html)

    def test_ingreso_sin_vehiculo(self):
        """#46 AC-2 — un ingreso sin tipo, placa ni foto se guarda igual que antes."""
        response = self._ingreso()
        self.assertRedirects(
            response, reverse("inteligencia:persona_detalle", args=[self.persona.pk])
        )
        paso = self.persona.ultimo_paso
        self.assertIsNone(paso.tipo_vehiculo)
        self.assertEqual(paso.placa, "")
        self.assertFalse(paso.foto_vehiculo)
        self.assertEqual(TipoVehiculo.objects.count(), 0)

    def test_tipo_nuevo_se_crea(self):
        """#46 AC-3 — un tipo que no existe se crea y el ingreso apunta a él."""
        self._ingreso(tipo_vehiculo="  Camioneta ")
        tipo = TipoVehiculo.objects.get()
        self.assertEqual(tipo.nombre, "Camioneta")
        self.assertEqual(self.persona.ultimo_paso.tipo_vehiculo, tipo)

    def test_tipo_existente_se_reutiliza(self):
        """#46 AC-4 — "  camioneta " y "CAMIONETA" reutilizan "Camioneta" (mayúsculas, tildes y
        espacios no importan); no se crea otro tipo."""
        TipoVehiculo.objects.create(nombre="Camioneta")
        TipoVehiculo.objects.create(nombre="Camión")
        self._ingreso(tipo_vehiculo="  camioneta ")
        self._ingreso(tipo_vehiculo="CAMIONETA")
        self._ingreso(tipo_vehiculo="camion")
        self.assertEqual(TipoVehiculo.objects.count(), 2)
        tipos = list(
            self.persona.pasos.exclude(tipo_vehiculo=None)
            .order_by("pk").values_list("tipo_vehiculo__nombre", flat=True)
        )
        self.assertEqual(tipos, ["Camioneta", "Camioneta", "Camión"])

    def test_datalist_de_tipos(self):
        """#46 AC-5 — el datalist de tipo de vehículo lista los tipos existentes."""
        TipoVehiculo.objects.create(nombre="Camioneta")
        TipoVehiculo.objects.create(nombre="Moto")
        html = self.client.get(self.url, {"cedula": self.persona.cedula}).content.decode()
        self.assertIn('list="lista-tipos-vehiculo"', html)
        lista = re.search(r'<datalist id="lista-tipos-vehiculo">(.*?)</datalist>', html).group(1)
        self.assertIn('<option value="Camioneta">', lista)
        self.assertIn('<option value="Moto">', lista)

    def test_placa_se_normaliza(self):
        """#46 AC-6 — "jcp 930" se guarda "JCP930" y "abc-12d" (moto) se guarda "ABC12D"."""
        self._ingreso(placa="jcp 930")
        self.assertEqual(self.persona.ultimo_paso.placa, "JCP930")
        self._ingreso(placa="abc-12d")
        self.assertEqual(self.persona.ultimo_paso.placa, "ABC12D")

    def test_placa_invalida_no_guarda(self):
        """#46 AC-7 — placas inválidas: error en el campo y no se crea Paso (ni Persona nueva)."""
        antes = Paso.objects.count()
        for placa in ["JCP93", "123ABC", "JCPX30", "JCP9300", "JC9300"]:
            response = self._ingreso(placa=placa)
            self.assertEqual(response.status_code, 200, placa)
            self.assertTrue(response.context["paso_form"].errors.get("placa"), placa)
            self.assertContains(response, "Placa inválida")
        self.assertEqual(Paso.objects.count(), antes)

        response = self.client.post(self.url, {
            "cedula": "77665544", "nombres": "Nueva Persona", "celular": "3001112233",
            "procedencia": "A", "destino": "B", "foto": _jpeg(), "placa": "XX1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Persona.objects.filter(cedula="77665544").exists())

    def test_foto_vehiculo_se_comprime_y_guarda_con_nombre_aleatorio(self):
        """#46 AC-8 — la foto del vehículo queda en JPEG ≤ 1280 px, sin EXIF, bajo
        inteligencia/vehiculos/ con un nombre que no contiene la cédula."""
        self._ingreso(foto_vehiculo=_jpeg_con_exif())
        paso = self.persona.ultimo_paso
        self.assertTrue(paso.foto_vehiculo.name.startswith("inteligencia/vehiculos/"))
        self.assertNotIn(self.persona.cedula, paso.foto_vehiculo.name)
        self.assertRegex(paso.foto_vehiculo.name, r"/[0-9a-f]{32}\.jpg$")
        with paso.foto_vehiculo.open("rb") as archivo:
            imagen = Image.open(archivo)
            imagen.load()
            self.assertEqual(imagen.format, "JPEG")
            self.assertLessEqual(max(imagen.size), 1280)
            self.assertNotIn(0x010F, imagen.getexif())

    def test_foto_vehiculo_invalida(self):
        """#46 AC-9 — un archivo que no es imagen, o de más de 10 MB, da el mismo error que la
        foto de la persona y no crea nada."""
        antes = Paso.objects.count()
        texto = SimpleUploadedFile("x.jpg", b"no soy una imagen", content_type="image/jpeg")
        response = self._ingreso(foto_vehiculo=texto)
        self.assertContains(response, "El archivo no es una imagen válida")

        enorme = SimpleUploadedFile(
            "x.jpg", b"0" * (10 * 1024 * 1024 + 1), content_type="image/jpeg"
        )
        response = self._ingreso(foto_vehiculo=enorme)
        self.assertContains(response, "La foto pesa más de 10 MB")
        self.assertEqual(Paso.objects.count(), antes)

    def test_foto_vehiculo_solo_por_vista_con_permiso(self):
        """#46 AC-10 — la foto del vehículo: con el módulo → 200 image/jpeg; solo SIGA → 403;
        anónimo → login; ingreso sin foto → 404. La ficha no enlaza el storage directo."""
        self._ingreso(foto_vehiculo=_jpeg())
        paso = self.persona.ultimo_paso
        sin_foto = self.persona.pasos.exclude(pk=paso.pk).get()
        url = reverse("inteligencia:paso_foto_vehiculo", args=[paso.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("private", response["Cache-Control"])
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\xff\xd8"))
        url_sin = reverse("inteligencia:paso_foto_vehiculo", args=[sin_foto.pk])
        self.assertEqual(self.client.get(url_sin).status_code, 404)

        ficha = self.client.get(reverse("inteligencia:persona_detalle", args=[self.persona.pk]))
        self.assertNotContains(ficha, "/media/")
        self.assertNotContains(ficha, paso.foto_vehiculo.name)

        self.client.logout()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

        self._login(self.siga, con_compania=True)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_precarga_tipo_y_placa_del_ultimo_ingreso(self):
        """#46 AC-11 — tipo y placa vienen precargados del último ingreso; la foto no."""
        self._ingreso(tipo_vehiculo="Moto", placa="ABC12D", foto_vehiculo=_jpeg())
        response = self.client.get(self.url, {"cedula": self.persona.cedula})
        self.assertEqual(response.context["paso_form"].initial["tipo_vehiculo"], "Moto")
        html = response.content.decode()
        self.assertRegex(html, r'<input[^>]*name="tipo_vehiculo"[^>]*value="Moto"')
        self.assertRegex(html, r'<input[^>]*name="placa"[^>]*value="ABC12D"')
        self.assertNotRegex(html, r'<input[^>]*name="foto_vehiculo"[^>]*value=')

    def test_ficha_muestra_vehiculo_por_ingreso(self):
        """#46 AC-12 — la ficha muestra tipo y placa de cada ingreso y la miniatura de la foto
        del vehículo por la vista autenticada."""
        self._ingreso(tipo_vehiculo="Moto", placa="ABC12D", foto_vehiculo=_jpeg())
        self._ingreso(tipo_vehiculo="Camioneta", placa="JCP930")
        paso_moto = self.persona.pasos.get(placa="ABC12D")
        html = self.client.get(
            reverse("inteligencia:persona_detalle", args=[self.persona.pk])
        ).content.decode()
        for texto in ["Vehículo: Moto", "ABC12D", "Vehículo: Camioneta", "JCP930"]:
            self.assertIn(texto, html)
        self.assertIn(
            f'src="{reverse("inteligencia:paso_foto_vehiculo", args=[paso_moto.pk])}?v=', html
        )
        self.assertEqual(html.count('alt="Foto del vehículo"'), 1)

    def test_log_busca_por_placa(self):
        """#46 AC-13 — el Log encuentra a la persona por la placa de cualquiera de sus ingresos,
        sin importar mayúsculas, espacios o guiones; el conteo de ingresos no se infla."""
        self._ingreso(placa="ABC12D")
        self._ingreso(placa="JCP930")
        otra = self._persona(cedula="52000999", nombres="Otra Persona", pasos=1)
        lista = reverse("inteligencia:paso_list")
        for q in ["abc12d", "ABC 12D", "abc-12d", "jcp930"]:
            response = self.client.get(lista, {"q": q})
            personas = list(response.context["personas"])
            self.assertEqual(personas, [self.persona], q)
            self.assertEqual(personas[0].num_pasos, 3, q)
        self.assertNotIn(otra, self.client.get(lista, {"q": "ZZZ999"}).context["personas"])
        self.assertEqual(self.client.get(lista, {"q": "ZZZ999"}).context["total"], 0)


@override_settings(STORAGES=_STORAGES, AUTHORIZED_EMAILS=_LISTA)
class RenombreIngresoTests(_Base):
    def setUp(self):
        super().setUp()
        self._login(self.intel)

    @staticmethod
    def _texto_visible(html):
        """Text a person can read: drop tags and their attributes, scripts and styles."""
        html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
        return re.sub(r"<[^>]+>", " ", html)

    def test_textos_dicen_ingreso_y_no_paso(self):
        """#46 AC-14 — Log, Registrar (con y sin cédula) y la ficha dicen "ingreso(s)" y no
        muestran "paso"/"pasos" como texto; los mensajes de éxito también."""
        persona = self._persona(pasos=3)
        uno = self._persona(cedula="52000333", nombres="Uno Solo", pasos=1)
        registrar = reverse("inteligencia:paso_registrar")
        paginas = {
            reverse("inteligencia:paso_list"): ["Log de ingresos", "3 ingresos", "1 ingreso"],
            registrar: ["Registrar ingreso"],
            f"{registrar}?cedula={persona.cedula}": ["Registrar ingreso", "Guardar ingreso",
                                                    "3 ingresos"],
            f"{registrar}?cedula=11223344": ["Registrar ingreso", "Guardar ingreso"],
            reverse("inteligencia:persona_detalle", args=[persona.pk]): [
                "Registrar nuevo ingreso", "Historial de ingresos (3)"],
            reverse("inteligencia:persona_detalle", args=[uno.pk]): ["Historial de ingresos (1)"],
        }
        for url, esperados in paginas.items():
            texto = self._texto_visible(self.client.get(url).content.decode())
            for esperado in esperados:
                self.assertIn(esperado, texto, url)
            self.assertNotRegex(texto, r"(?i)\bpasos?\b", url)

        response = self.client.post(
            registrar, {"cedula": persona.cedula, "procedencia": "A", "destino": "B"}, follow=True
        )
        self.assertContains(response, f"Ingreso de {persona.nombres} guardado.")
        response = self.client.post(registrar, {
            "cedula": "44556677", "nombres": "Nueva Persona", "celular": "3001112233",
            "procedencia": "A", "destino": "B", "foto": _jpeg(),
        }, follow=True)
        self.assertContains(response, "Persona Nueva Persona registrada e ingreso guardado.")

    def test_invariantes_se_mantienen(self):
        """#46 AC-15 — los ingresos siguen sin editarse ni borrarse; TipoVehiculo y los campos
        nuevos quedan fuera del respaldo y de SIGA; la versión del respaldo no mira inteligencia."""
        from apps.inteligencia import urls

        nombres = {p.name for p in urls.urlpatterns}
        self.assertFalse({n for n in nombres if re.search(r"paso_(editar|borrar|eliminar)", n)})
        self.assertNotIn("inteligencia", APPS_MIGRACIONES)
        modelos = {
            (m[1] if isinstance(m, tuple) else m).__name__ for m in MODELOS_RESPALDO
        }
        self.assertTrue({"TipoVehiculo", "Paso", "Persona"}.isdisjoint(modelos))

        persona = self._persona(pasos=1)
        paso = persona.pasos.get()
        url = reverse("inteligencia:paso_foto_vehiculo", args=[paso.pk])
        self.assertEqual(self.client.post(url).status_code, 405)

        self._login(self.siga, con_compania=True)
        for ruta in ["/", "/movimientos/"]:
            response = self.client.get(ruta)
            self.assertNotContains(response, "Vehículo", status_code=response.status_code)
            self.assertNotContains(
                response, "lista-tipos-vehiculo", status_code=response.status_code
            )
