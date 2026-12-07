from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from .models import Empleado, TipoIngreso, TipoDeduccion, Transaccion
from .forms import EmpleadoForm, TipoIngresoForm, TipoDeduccionForm, TransaccionForm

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
    return render(request, 'nomina/transacciones/list.html', {'transacciones': transacciones})
    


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
    ciclo = {
        Transaccion.EstadoTransaccion.PENDIENTE: Transaccion.EstadoTransaccion.PROCESADA,
        Transaccion.EstadoTransaccion.PROCESADA: Transaccion.EstadoTransaccion.CANCELADA,
        Transaccion.EstadoTransaccion.CANCELADA: Transaccion.EstadoTransaccion.PENDIENTE,
    }
    transaccion.estado = ciclo.get(transaccion.estado, Transaccion.EstadoTransaccion.PENDIENTE)
    transaccion.save()
    return redirect('nomina:transacciones_list')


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