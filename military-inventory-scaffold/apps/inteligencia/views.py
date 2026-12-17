"""Log de Inteligencia screens (issue #38, RF-29), mounted at /inteligencia/.

Every view is gated by module (`requiere_inteligencia`); on top of that,
`apps.accounts.middleware.ModuloMiddleware` 403s the whole prefix for users
without the module. There is deliberately no view to edit or delete a Paso.
"""
from datetime import datetime, time

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.accounts.permissions import requiere_admin_inteligencia, requiere_inteligencia

from .forms import CedulaForm, PasoForm, PersonaEditarForm, PersonaNuevaForm, normalizar_cedula
from .models import Paso, Persona, TipoVehiculo, normalizar_placa, normalizar_texto

POR_PAGINA = 100


def _parse_fecha(valor):
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _buscar_personas(qs, q):
    """Cédula (normalized like RF-21), name ignoring accents and case, or the
    placa of any of their ingresos (issue #46). The placa match goes through a
    subquery so the join can't inflate the paso count of `paso_list`."""
    if not q:
        return qs
    filtro = Q(nombres_busqueda__contains=normalizar_texto(q))
    cedula = normalizar_cedula(q)
    if cedula.isascii() and cedula.isdigit():
        filtro |= Q(cedula__contains=cedula)
    placa = normalizar_placa(q)
    es_placa = placa.isascii() and placa.isalnum()
    if es_placa and any(c.isalpha() for c in placa) and any(c.isdigit() for c in placa):
        filtro |= Q(pk__in=Paso.objects.filter(placa__contains=placa).values("persona_id"))
    return qs.filter(filtro)


def _sugerencias():
    """Recent distinct values for the procedencia/destino datalists (P-10)."""
    recientes = Paso.objects.order_by("-fecha_hora").values_list("procedencia", "destino")[:300]
    procedencias, destinos = [], []
    for procedencia, destino in recientes:
        if procedencia not in procedencias:
            procedencias.append(procedencia)
        if destino not in destinos:
            destinos.append(destino)
    return {
        "procedencias": procedencias[:50],
        "destinos": destinos[:50],
        "tipos_vehiculo": TipoVehiculo.objects.values_list("nombre", flat=True),
    }


@requiere_inteligencia
def paso_list(request):
    """The log grouped by persona (issue #40): one row per persona with at least
    one paso, newest last paso first. The date filter narrows which pasos count,
    so the last paso, the order and the count only use pasos inside the range."""
    q = request.GET.get("q", "").strip()
    desde = _parse_fecha(request.GET.get("desde"))
    hasta = _parse_fecha(request.GET.get("hasta"))
    tz = timezone.get_current_timezone()
    limites = {}
    if desde:
        limites["fecha_hora__gte"] = timezone.make_aware(datetime.combine(desde, time.min), tz)
    if hasta:
        limites["fecha_hora__lte"] = timezone.make_aware(datetime.combine(hasta, time.max), tz)
    rango = Q(**limites)
    rango_persona = (
        Q(**{f"pasos__{campo}": valor for campo, valor in limites.items()}) if limites else None
    )

    personas = (
        _buscar_personas(Persona.objects.all(), q)
        .annotate(
            ultimo=Max("pasos__fecha_hora", filter=rango_persona),
            num_pasos=Count("pasos", filter=rango_persona),
        )
        .filter(num_pasos__gt=0)
        .order_by("-ultimo", "-pk")
    )
    pagina = Paginator(personas, POR_PAGINA).get_page(request.GET.get("page"))

    # The last paso in range of each persona on this page, in one query.
    ultimos = {}
    pasos = Paso.objects.filter(rango, persona__in=[p.pk for p in pagina.object_list])
    for paso in pasos.order_by("persona_id", "-fecha_hora", "-pk"):
        ultimos.setdefault(paso.persona_id, paso)
    for persona in pagina.object_list:
        persona.ultimo_en_rango = ultimos.get(persona.pk)

    return render(
        request,
        "inteligencia/paso_list.html",
        {
            "pagina": pagina,
            "personas": pagina.object_list,
            "total": pagina.paginator.count,
            "q": q,
            "desde": desde.isoformat() if desde else "",
            "hasta": hasta.isoformat() if hasta else "",
        },
    )


@requiere_inteligencia
def paso_registrar(request):
    """Step 1: type the cédula (GET ?cedula=). Step 2: if the persona exists,
    show them and ask only procedencia/destino (prefilled from their last
    paso); otherwise ask everything, photo included. Fecha/hora and usuario
    are always set server-side (AC-10). The vehicle (issue #46) is optional;
    tipo and placa are prefilled from the last paso, the photo never."""
    datos = request.POST if request.method == "POST" else request.GET
    cedula_form = CedulaForm(datos) if "cedula" in datos else CedulaForm()
    contexto = {"cedula_form": cedula_form, **_sugerencias()}
    if not cedula_form.is_bound or not cedula_form.is_valid():
        return render(request, "inteligencia/paso_registrar.html", contexto)

    cedula = cedula_form.cleaned_data["cedula"]
    persona = Persona.objects.filter(cedula=cedula).first()
    contexto.update(cedula=cedula, persona=persona)

    if request.method != "POST":
        ultimo = persona.ultimo_paso if persona else None
        inicial = {}
        if ultimo:
            inicial = {
                "procedencia": ultimo.procedencia,
                "destino": ultimo.destino,
                "tipo_vehiculo": ultimo.tipo_vehiculo.nombre if ultimo.tipo_vehiculo else "",
                "placa": ultimo.placa,
            }
        contexto["paso_form"] = PasoForm(initial=inicial)
        contexto["persona_form"] = None if persona else PersonaNuevaForm()
        return render(request, "inteligencia/paso_registrar.html", contexto)

    paso_form = PasoForm(request.POST, request.FILES)
    persona_form = None if persona else PersonaNuevaForm(request.POST, request.FILES)
    contexto.update(paso_form=paso_form, persona_form=persona_form)
    if not paso_form.is_valid() or (persona_form and not persona_form.is_valid()):
        return render(request, "inteligencia/paso_registrar.html", contexto)

    nueva = persona is None
    try:
        with transaction.atomic():
            if nueva:
                persona = persona_form.save(commit=False)
                persona.cedula = cedula
                persona.creado_por = request.user
                persona.save()
            paso_form.guardar(persona, request.user)
    except IntegrityError:
        # Someone registered the same cédula a moment ago: start over with it.
        messages.error(request, "Esa cédula se acaba de registrar. Revise y vuelva a guardar.")
        return redirect(f"{request.path}?cedula={cedula}")

    if nueva:
        messages.success(request, f"Persona {persona.nombres} registrada e ingreso guardado.")
    else:
        messages.success(request, f"Ingreso de {persona.nombres} guardado.")
    return redirect("inteligencia:persona_detalle", pk=persona.pk)


@requiere_inteligencia
def persona_detalle(request, pk):
    persona = get_object_or_404(Persona, pk=pk)
    pasos = persona.pasos.select_related("usuario", "tipo_vehiculo").order_by("-fecha_hora", "-pk")
    return render(
        request, "inteligencia/persona_detalle.html", {"persona": persona, "pasos": pasos}
    )


@requiere_admin_inteligencia
def persona_editar(request, pk):
    persona = get_object_or_404(Persona, pk=pk)
    foto_anterior = persona.foto.name
    if request.method == "POST":
        form = PersonaEditarForm(request.POST, request.FILES, instance=persona)
        if form.is_valid():
            form.save()
            if foto_anterior and persona.foto.name != foto_anterior:
                persona.foto.storage.delete(foto_anterior)
            messages.success(request, "Datos de la persona actualizados.")
            return redirect("inteligencia:persona_detalle", pk=persona.pk)
    else:
        form = PersonaEditarForm(instance=persona)
    return render(
        request, "inteligencia/persona_form.html", {"form": form, "persona": persona}
    )


def _servir_foto(campo):
    """Stream a photo through Django so it is never publicly reachable in the
    bucket (#38 AC-15, #46 AC-10)."""
    if not campo:
        raise Http404
    try:
        archivo = campo.open("rb")
    except (FileNotFoundError, OSError) as exc:
        raise Http404 from exc
    respuesta = FileResponse(archivo, content_type="image/jpeg")
    respuesta["Cache-Control"] = "private, max-age=3600"
    return respuesta


@require_http_methods(["GET", "HEAD"])
@requiere_inteligencia
def persona_foto(request, pk):
    """Only authenticated users with the module get the photo."""
    return _servir_foto(get_object_or_404(Persona, pk=pk).foto)


@require_http_methods(["GET", "HEAD"])
@requiere_inteligencia
def paso_foto_vehiculo(request, pk):
    """The vehicle photo of one ingreso (issue #46), same rules as persona_foto."""
    return _servir_foto(get_object_or_404(Paso, pk=pk).foto_vehiculo)
