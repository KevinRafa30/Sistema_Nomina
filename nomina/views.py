from datetime import date
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum, Count, Min, Max
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from .models import Empleado, TipoIngreso, TipoDeduccion, Transaccion, AsientoContable
from .forms import EmpleadoForm, TipoIngresoForm, TipoDeduccionForm, TransaccionForm
from .services import ContabilidadServiceError, enviar_asiento_contabilidad

# Helper properties para facilitar acceso a campos requeridos en vistas y templates
if not hasattr(Transaccion, 'concepto'):
    @property
    def transaccion_concepto(self):
        if self.tipo_transaccion == Transaccion.TipoTransaccion.INGRESO:
            return self.tipo_ingreso.nombre if self.tipo_ingreso else '-'
        elif self.tipo_transaccion == Transaccion.TipoTransaccion.DEDUCCION:
            return self.tipo_deduccion.nombre if self.tipo_deduccion else '-'
        return '-'
    Transaccion.concepto = transaccion_concepto

if not hasattr(Transaccion, 'tipo'):
    @property
    def transaccion_tipo(self):
        return self.tipo_transaccion
    Transaccion.tipo = transaccion_tipo


# ==========================================
# Empleados
# ==========================================
def empleados_list(request):
    busqueda = request.GET.get('busqueda') or request.GET.get('q') or request.GET.get('buscar') or ''
    busqueda = busqueda.strip()
    empleados = Empleado.objects.all()
    if busqueda:
        busqueda_limpia = busqueda.replace('-', '').replace(' ', '')
        empleados = empleados.filter(
            Q(nombre__icontains=busqueda) |
            Q(cedula__icontains=busqueda) |
            Q(cedula__icontains=busqueda_limpia)
        )
    return render(request, 'nomina/empleados/list.html', {
        'empleados': empleados,
        'busqueda': busqueda,
        'q': busqueda,
    })


def empleado_create(request):
    if request.method == 'POST':
        form = EmpleadoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('nomina:empleados_list')
    else:
        form = EmpleadoForm()
    return render(request, 'nomina/empleados/form.html', {
        'form': form,
        'titulo': 'Registrar Empleado',
    })


def empleado_update(request, pk):
    empleado = get_object_or_404(Empleado, pk=pk)
    if request.method == 'POST':
        form = EmpleadoForm(request.POST, instance=empleado)
        if form.is_valid():
            form.save()
            return redirect('nomina:empleados_list')
    else:
        form = EmpleadoForm(instance=empleado)
    return render(request, 'nomina/empleados/form.html', {
        'form': form,
        'titulo': 'Editar Empleado',
        'empleado': empleado,
    })


def empleado_toggle_estado(request, pk):
    empleado = get_object_or_404(Empleado, pk=pk)
    if hasattr(empleado, 'estado'):
        empleado.estado = not empleado.estado
        empleado.save()
    return redirect('nomina:empleados_list')


# ==========================================
# Tipos de Ingreso
# ==========================================
def tipos_ingreso_list(request):
    tipos = TipoIngreso.objects.all()
    return render(request, 'nomina/ingresos/list.html', {
        'tipos': tipos,
        'tipos_ingreso': tipos,
    })


def tipo_ingreso_create(request):
    if request.method == 'POST':
        form = TipoIngresoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('nomina:tipos_ingreso_list')
    else:
        form = TipoIngresoForm()
    return render(request, 'nomina/ingresos/form.html', {
        'form': form,
        'titulo': 'Nuevo Tipo de Ingreso',
    })


def tipo_ingreso_update(request, pk):
    tipo = get_object_or_404(TipoIngreso, pk=pk)
    if request.method == 'POST':
        form = TipoIngresoForm(request.POST, instance=tipo)
        if form.is_valid():
            form.save()
            return redirect('nomina:tipos_ingreso_list')
    else:
        form = TipoIngresoForm(instance=tipo)
    return render(request, 'nomina/ingresos/form.html', {
        'form': form,
        'titulo': 'Editar Tipo de Ingreso',
        'tipo': tipo,
        'tipo_ingreso': tipo,
    })


def tipo_ingreso_toggle_estado(request, pk):
    tipo = get_object_or_404(TipoIngreso, pk=pk)
    tipo.estado = not tipo.estado
    tipo.save()
    return redirect('nomina:tipos_ingreso_list')


# ==========================================
# Tipos de Deducción
# ==========================================
def tipos_deduccion_list(request):
    tipos = TipoDeduccion.objects.all()
    return render(request, 'nomina/deducciones/list.html', {
        'tipos': tipos,
        'tipos_deduccion': tipos,
    })


def tipo_deduccion_create(request):
    if request.method == 'POST':
        form = TipoDeduccionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('nomina:tipos_deduccion_list')
    else:
        form = TipoDeduccionForm()
    return render(request, 'nomina/deducciones/form.html', {
        'form': form,
        'titulo': 'Nuevo Tipo de Deducción',
    })


def tipo_deduccion_update(request, pk):
    tipo = get_object_or_404(TipoDeduccion, pk=pk)
    if request.method == 'POST':
        form = TipoDeduccionForm(request.POST, instance=tipo)
        if form.is_valid():
            form.save()
            return redirect('nomina:tipos_deduccion_list')
    else:
        form = TipoDeduccionForm(instance=tipo)
    return render(request, 'nomina/deducciones/form.html', {
        'form': form,
        'titulo': 'Editar Tipo de Deducción',
        'tipo': tipo,
        'tipo_deduccion': tipo,
    })


def tipo_deduccion_toggle_estado(request, pk):
    tipo = get_object_or_404(TipoDeduccion, pk=pk)
    tipo.estado = not tipo.estado
    tipo.save()
    return redirect('nomina:tipos_deduccion_list')


# ==========================================
# Transacciones
# ==========================================
def transacciones_list(request):
    transacciones = Transaccion.objects.select_related('empleado', 'tipo_ingreso', 'tipo_deduccion').all()

    empleado_id = (request.GET.get('empleado') or '').strip()
    tipo_transaccion = (request.GET.get('tipo_transaccion') or '').strip()
    concepto = (request.GET.get('concepto') or '').strip()
    estado = (request.GET.get('estado') or '').strip()
    fecha_desde = (request.GET.get('fecha_desde') or '').strip()
    fecha_hasta = (request.GET.get('fecha_hasta') or '').strip()

    if empleado_id.isdigit():
        transacciones = transacciones.filter(empleado_id=int(empleado_id))

    if tipo_transaccion in (Transaccion.TipoTransaccion.INGRESO, Transaccion.TipoTransaccion.DEDUCCION):
        transacciones = transacciones.filter(tipo_transaccion=tipo_transaccion)

    if concepto:
        if concepto.startswith('ingreso:') and concepto.split(':', 1)[1].isdigit():
            transacciones = transacciones.filter(
                tipo_transaccion=Transaccion.TipoTransaccion.INGRESO,
                tipo_ingreso_id=int(concepto.split(':', 1)[1]),
            )
        elif concepto.startswith('deduccion:') and concepto.split(':', 1)[1].isdigit():
            transacciones = transacciones.filter(
                tipo_transaccion=Transaccion.TipoTransaccion.DEDUCCION,
                tipo_deduccion_id=int(concepto.split(':', 1)[1]),
            )
        elif concepto.isdigit():
            concepto_id = int(concepto)
            if tipo_transaccion == Transaccion.TipoTransaccion.INGRESO:
                transacciones = transacciones.filter(tipo_ingreso_id=concepto_id)
            elif tipo_transaccion == Transaccion.TipoTransaccion.DEDUCCION:
                transacciones = transacciones.filter(tipo_deduccion_id=concepto_id)
            else:
                transacciones = transacciones.filter(Q(tipo_ingreso_id=concepto_id) | Q(tipo_deduccion_id=concepto_id))

    if estado in (
        Transaccion.EstadoTransaccion.PENDIENTE,
        Transaccion.EstadoTransaccion.PROCESADA,
        Transaccion.EstadoTransaccion.CANCELADA,
    ):
        transacciones = transacciones.filter(estado=estado)

    fecha_desde_dt = parse_date(fecha_desde) if fecha_desde else None
    if fecha_desde_dt:
        transacciones = transacciones.filter(fecha__gte=fecha_desde_dt)

    fecha_hasta_dt = parse_date(fecha_hasta) if fecha_hasta else None
    if fecha_hasta_dt:
        transacciones = transacciones.filter(fecha__lte=fecha_hasta_dt)

    totales = transacciones.aggregate(
        total_ingresos=Sum('monto', filter=Q(tipo_transaccion=Transaccion.TipoTransaccion.INGRESO)),
        total_deducciones=Sum('monto', filter=Q(tipo_transaccion=Transaccion.TipoTransaccion.DEDUCCION)),
        cantidad=Count('id'),
    )
    total_ingresos = totales['total_ingresos'] or Decimal('0.00')
    total_deducciones = totales['total_deducciones'] or Decimal('0.00')
    neto_pagar = total_ingresos - total_deducciones
    cantidad_transacciones = totales['cantidad'] or 0

    filtros = {
        'empleado': empleado_id,
        'tipo_transaccion': tipo_transaccion,
        'concepto': concepto,
        'estado': estado,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
    }

    return render(request, 'nomina/transacciones/list.html', {
        'transacciones': transacciones,
        'empleados': Empleado.objects.all(),
        'tipos_ingreso': TipoIngreso.objects.all(),
        'tipos_deduccion': TipoDeduccion.objects.all(),
        'total_ingresos': total_ingresos,
        'total_deducciones': total_deducciones,
        'neto_pagar': neto_pagar,
        'cantidad_transacciones': cantidad_transacciones,
        'filtros': filtros,
        'hay_filtros': any(filtros.values()),
    })
    


def _contexto_transaccion_form(form, titulo, transaccion=None):
    """Construye el contexto del formulario de transacción incluyendo conceptos precargados."""
    if form.is_bound:
        tipo_actual = (form.data.get('tipo_transaccion') or '').strip()
    elif transaccion is not None:
        tipo_actual = transaccion.tipo_transaccion
    else:
        tipo_actual = ''

    conceptos = []
    selected_concepto_id = ''
    if tipo_actual == Transaccion.TipoTransaccion.INGRESO:
        conceptos = TipoIngreso.objects.filter(estado=True)
        selected_concepto_id = (
            form.data.get('tipo_ingreso', '')
            if form.is_bound
            else (transaccion.tipo_ingreso_id or '' if transaccion else '')
        )
    elif tipo_actual == Transaccion.TipoTransaccion.DEDUCCION:
        conceptos = TipoDeduccion.objects.filter(estado=True)
        selected_concepto_id = (
            form.data.get('tipo_deduccion', '')
            if form.is_bound
            else (transaccion.tipo_deduccion_id or '' if transaccion else '')
        )

    contexto = {
        'form': form,
        'titulo': titulo,
        'tipo_actual': tipo_actual,
        'conceptos': conceptos,
        'selected_concepto_id': selected_concepto_id,
    }
    if transaccion is not None:
        contexto['transaccion'] = transaccion
    return contexto


def transaccion_create(request):
    if request.method == 'POST':
        form = TransaccionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('nomina:transacciones_list')
    else:
        form = TransaccionForm()
    return render(
        request,
        'nomina/transacciones/form.html',
        _contexto_transaccion_form(form, 'Nueva Transacción'),
    )


def transaccion_update(request, pk):
    transaccion = get_object_or_404(Transaccion, pk=pk)
    if transaccion.id_asiento is not None:
        messages.warning(
            request,
            f'La transacción #{transaccion.pk} ya fue contabilizada (Asiento #{transaccion.id_asiento}) y no puede ser editada.',
        )
        return redirect('nomina:transacciones_list')

    if request.method == 'POST':
        form = TransaccionForm(request.POST, instance=transaccion)
        if form.is_valid():
            form.save()
            return redirect('nomina:transacciones_list')
    else:
        form = TransaccionForm(instance=transaccion)
    return render(
        request,
        'nomina/transacciones/form.html',
        _contexto_transaccion_form(form, 'Editar Transacción', transaccion=transaccion),
    )


def transaccion_toggle_estado(request, pk):
    transaccion = get_object_or_404(Transaccion, pk=pk)
    if transaccion.id_asiento is not None:
        messages.warning(
            request,
            f'La transacción #{transaccion.pk} ya fue contabilizada (Asiento #{transaccion.id_asiento}) y su estado no puede modificarse.',
        )
        return redirect('nomina:transacciones_list')

    ciclo = {
        Transaccion.EstadoTransaccion.PENDIENTE: Transaccion.EstadoTransaccion.PROCESADA,
        Transaccion.EstadoTransaccion.PROCESADA: Transaccion.EstadoTransaccion.CANCELADA,
        Transaccion.EstadoTransaccion.CANCELADA: Transaccion.EstadoTransaccion.PENDIENTE,
    }
    transaccion.estado = ciclo.get(transaccion.estado, Transaccion.EstadoTransaccion.PENDIENTE)
    transaccion.save()
    return redirect('nomina:transacciones_list')


# ==========================================
# Contabilización y Asientos Contables
# ==========================================
def _obtener_pendientes_contabilizacion(fecha_desde='', fecha_hasta=''):
    """Obtiene transacciones no canceladas sin asiento asignado y sus totales."""
    pendientes = (
        Transaccion.objects.select_related('empleado', 'tipo_ingreso', 'tipo_deduccion')
        .filter(id_asiento__isnull=True)
        .exclude(estado=Transaccion.EstadoTransaccion.CANCELADA)
    )

    fecha_desde_dt = parse_date(fecha_desde) if fecha_desde else None
    if fecha_desde_dt:
        pendientes = pendientes.filter(fecha__gte=fecha_desde_dt)

    fecha_hasta_dt = parse_date(fecha_hasta) if fecha_hasta else None
    if fecha_hasta_dt:
        pendientes = pendientes.filter(fecha__lte=fecha_hasta_dt)

    totales = pendientes.aggregate(
        total_ingresos=Sum('monto', filter=Q(tipo_transaccion=Transaccion.TipoTransaccion.INGRESO)),
        total_deducciones=Sum('monto', filter=Q(tipo_transaccion=Transaccion.TipoTransaccion.DEDUCCION)),
        cantidad=Count('id'),
        fecha_min=Min('fecha'),
        fecha_max=Max('fecha'),
    )
    total_ingresos = totales['total_ingresos'] or Decimal('0.00')
    total_deducciones = totales['total_deducciones'] or Decimal('0.00')
    monto_neto = total_ingresos - total_deducciones
    cantidad_pendientes = totales['cantidad'] or 0

    return {
        'pendientes': pendientes,
        'total_ingresos': total_ingresos,
        'total_deducciones': total_deducciones,
        'monto_neto': monto_neto,
        'cantidad_pendientes': cantidad_pendientes,
        'fecha_min': totales['fecha_min'],
        'fecha_max': totales['fecha_max'],
    }


def _construir_descripcion_periodo(fecha_desde, fecha_hasta, fecha_min=None, fecha_max=None):
    inicio = fecha_desde or (fecha_min.isoformat() if fecha_min else date.today().isoformat())
    fin = fecha_hasta or (fecha_max.isoformat() if fecha_max else inicio)
    return f'Asiento de Nominas correspondiente al periodo {inicio} a {fin}'


def contabilizacion_view(request):
    fecha_desde = (request.GET.get('fecha_desde') or '').strip()
    fecha_hasta = (request.GET.get('fecha_hasta') or '').strip()

    resumen = _obtener_pendientes_contabilizacion(fecha_desde, fecha_hasta)

    asientos = AsientoContable.objects.select_related('empleado').order_by('-fecha_asiento', '-id')
    totales_asientos = asientos.aggregate(
        total_db=Sum('monto_asiento', filter=Q(tipo_movimiento=AsientoContable.TipoMovimiento.DB)),
        total_cr=Sum('monto_asiento', filter=Q(tipo_movimiento=AsientoContable.TipoMovimiento.CR)),
    )
    total_db = totales_asientos['total_db'] or Decimal('0.00')
    total_cr = totales_asientos['total_cr'] or Decimal('0.00')
    esta_cuadrado = total_db == total_cr

    descripcion_sugerida = _construir_descripcion_periodo(
        fecha_desde,
        fecha_hasta,
        resumen['fecha_min'],
        resumen['fecha_max'],
    )

    return render(request, 'nomina/asientos/contabilizar.html', {
        'pendientes': resumen['pendientes'],
        'total_ingresos': resumen['total_ingresos'],
        'total_deducciones': resumen['total_deducciones'],
        'monto_neto': resumen['monto_neto'],
        'cantidad_pendientes': resumen['cantidad_pendientes'],
        'asientos': asientos,
        'total_db': total_db,
        'total_cr': total_cr,
        'esta_cuadrado': esta_cuadrado,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
        'descripcion_sugerida': descripcion_sugerida,
        'ws_conectado': bool(getattr(settings, 'CONTABILIDAD_WS_URL', '')),
        'auxiliar_id': settings.CONTABILIDAD_AUXILIAR_ID,
        'cuenta_db': settings.CONTABILIDAD_CUENTA_DB,
        'cuenta_cr': settings.CONTABILIDAD_CUENTA_CR,
    })


@require_POST
def contabilizar_periodo(request):
    fecha_desde = (request.POST.get('fecha_desde') or '').strip()
    fecha_hasta = (request.POST.get('fecha_hasta') or '').strip()
    descripcion = (request.POST.get('descripcion') or '').strip()

    resumen = _obtener_pendientes_contabilizacion(fecha_desde, fecha_hasta)
    if resumen['cantidad_pendientes'] == 0:
        messages.warning(request, 'No hay transacciones pendientes por contabilizar en el período seleccionado.')
        return redirect('nomina:contabilizacion')

    monto_neto = resumen['monto_neto']
    if monto_neto <= Decimal('0.00'):
        messages.error(
            request,
            f'No se puede contabilizar: el monto neto resultante (RD$ {monto_neto:.2f}) debe ser mayor que cero.',
        )
        return redirect('nomina:contabilizacion')

    if not descripcion:
        descripcion = _construir_descripcion_periodo(
            fecha_desde,
            fecha_hasta,
            resumen['fecha_min'],
            resumen['fecha_max'],
        )

    pendientes_ids = list(resumen['pendientes'].values_list('id', flat=True))
    hoy = date.today()

    try:
        resultado = enviar_asiento_contabilidad(descripcion, monto_neto, fecha_asiento=hoy)
    except ContabilidadServiceError as exc:
        messages.error(request, str(exc))
        return redirect('nomina:contabilizacion')

    id_asiento = resultado['id_asiento']
    simulado = resultado['simulado']
    estado_asiento = 'Simulado' if simulado else 'Enviado'

    with transaction.atomic():
        actualizadas = Transaccion.objects.filter(
            id__in=pendientes_ids,
            id_asiento__isnull=True,
        ).update(
            id_asiento=id_asiento,
            estado=Transaccion.EstadoTransaccion.PROCESADA,
        )

        AsientoContable.objects.bulk_create([
            AsientoContable(
                id_asiento_externo=id_asiento,
                descripcion=descripcion,
                empleado=None,
                cuenta=f'{settings.CONTABILIDAD_CUENTA_DB} - Gastos de Nomina Empresa',
                tipo_movimiento=AsientoContable.TipoMovimiento.DB,
                fecha_asiento=hoy,
                monto_asiento=monto_neto,
                estado=estado_asiento,
            ),
            AsientoContable(
                id_asiento_externo=id_asiento,
                descripcion=descripcion,
                empleado=None,
                cuenta=f'{settings.CONTABILIDAD_CUENTA_CR} - Salarios y Sueldos Empleados',
                tipo_movimiento=AsientoContable.TipoMovimiento.CR,
                fecha_asiento=hoy,
                monto_asiento=monto_neto,
                estado=estado_asiento,
            ),
        ])

    modo_texto = 'en modo simulación local' if simulado else 'mediante el Web Service de Contabilidad'
    messages.success(
        request,
        f'Contabilización completada {modo_texto}. Asiento #{id_asiento} asignado a {actualizadas} transacción(es) por RD$ {monto_neto:.2f}.',
    )
    return redirect('nomina:contabilizacion')


# ==========================================
# Endpoint HTMX para Conceptos Dinámicos
# ==========================================
def obtener_conceptos(request):
    tipo = (
        request.GET.get('tipo')
        or request.GET.get('tipo_transaccion')
        or request.POST.get('tipo')
        or request.POST.get('tipo_transaccion')
        or ''
    ).strip()

    tipo_normalizado = ''
    conceptos = []
    if tipo.lower() in ['ingreso', 'ingresos'] or tipo == Transaccion.TipoTransaccion.INGRESO:
        tipo_normalizado = Transaccion.TipoTransaccion.INGRESO
        conceptos = TipoIngreso.objects.filter(estado=True)
    elif tipo.lower() in ['deduccion', 'deducción', 'deducciones'] or tipo == Transaccion.TipoTransaccion.DEDUCCION:
        tipo_normalizado = Transaccion.TipoTransaccion.DEDUCCION
        conceptos = TipoDeduccion.objects.filter(estado=True)

    return render(request, 'nomina/transacciones/partials/opciones_concepto.html', {
        'tipo': tipo_normalizado,
        'conceptos': conceptos,
    })