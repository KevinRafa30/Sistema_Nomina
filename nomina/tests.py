from decimal import Decimal
from datetime import date
from unittest.mock import Mock, patch
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.core.exceptions import ValidationError
from .validators import validar_cedula_dominicana
from .models import TipoIngreso, TipoDeduccion, Empleado, Transaccion, AsientoContable
from .forms import EmpleadoForm, TransaccionForm
from .services import ContabilidadServiceError, enviar_asiento_contabilidad


class CedulaValidatorTest(TestCase):
    def test_valid_cedula(self):
        self.assertTrue(validar_cedula_dominicana('40200571939'))
        self.assertTrue(validar_cedula_dominicana('402-0057193-9'))
        self.assertTrue(validar_cedula_dominicana('00100000017'))

    def test_invalid_cedula_length(self):
        with self.assertRaises(ValidationError):
            validar_cedula_dominicana('12345')

    def test_invalid_cedula_all_zeros(self):
        with self.assertRaises(ValidationError):
            validar_cedula_dominicana('00000000000')

    def test_invalid_cedula_checksum(self):
        with self.assertRaises(ValidationError):
            validar_cedula_dominicana('40200571931')


class ModelosNominaTest(TestCase):
    def setUp(self):
        self.tipo_ingreso = TipoIngreso.objects.create(
            nombre='Horas Extras',
            depende_de_salario=True,
            estado=True
        )
        self.tipo_deduccion = TipoDeduccion.objects.create(
            nombre='Seguro Médico',
            depende_de_salario=False,
            estado=True
        )
        self.empleado = Empleado.objects.create(
            cedula='40200571939',
            nombre='Juan Pérez',
            departamento='Tecnología',
            puesto='Desarrollador',
            salario_mensual=Decimal('75000.00'),
            id_nomina='NOM-001'
        )

    def test_creacion_empleado_valido(self):
        self.assertEqual(self.empleado.nombre, 'Juan Pérez')
        self.empleado.full_clean()

    def test_empleado_cedula_invalida(self):
        empleado_invalido = Empleado(
            cedula='00011122233',
            nombre='Carlos Gómez',
            salario_mensual=Decimal('50000.00'),
            id_nomina='NOM-002'
        )
        with self.assertRaises(ValidationError):
            empleado_invalido.full_clean()

    def test_creacion_transaccion(self):
        transaccion = Transaccion.objects.create(
            empleado=self.empleado,
            tipo_transaccion=Transaccion.TipoTransaccion.INGRESO,
            tipo_ingreso=self.tipo_ingreso,
            fecha=date.today(),
            monto=Decimal('5000.00')
        )
        self.assertEqual(transaccion.estado, Transaccion.EstadoTransaccion.PENDIENTE)
        self.assertEqual(transaccion.empleado, self.empleado)

    def test_creacion_asiento_contable(self):
        asiento = AsientoContable.objects.create(
            descripcion='Pago nómina quincenal',
            empleado=self.empleado,
            cuenta='6101-01',
            tipo_movimiento=AsientoContable.TipoMovimiento.DB,
            fecha_asiento=date.today(),
            monto_asiento=Decimal('75000.00'),
            estado='Pendiente'
        )
        self.assertEqual(asiento.cuenta, '6101-01')
        self.assertEqual(asiento.tipo_movimiento, AsientoContable.TipoMovimiento.DB)


class FormsNominaTest(TestCase):
    def setUp(self):
        self.empleado = Empleado.objects.create(
            cedula='40200571939',
            nombre='Ana Torres',
            salario_mensual=Decimal('50000.00'),
            id_nomina='NOM-003'
        )
        self.tipo_ingreso = TipoIngreso.objects.create(nombre='Bono Desempeño', estado=True)
        self.tipo_deduccion = TipoDeduccion.objects.create(nombre='Cooperativa', estado=True)

    def test_empleado_form_salario_positivo(self):
        form = EmpleadoForm(data={
            'cedula': '00100000017',
            'nombre': 'Luis Martínez',
            'departamento': 'Ventas',
            'puesto': 'Ejecutivo',
            'salario_mensual': '45000.00',
            'id_nomina': 'NOM-004'
        })
        self.assertTrue(form.is_valid())

    def test_empleado_form_salario_cero_o_negativo(self):
        form = EmpleadoForm(data={
            'cedula': '00100000017',
            'nombre': 'Luis Martínez',
            'salario_mensual': '0.00',
            'id_nomina': 'NOM-004'
        })
        self.assertFalse(form.is_valid())
        self.assertIn('salario_mensual', form.errors)

    def test_transaccion_form_ingreso_sin_tipo_ingreso(self):
        form = TransaccionForm(data={
            'empleado': self.empleado.id,
            'tipo_transaccion': Transaccion.TipoTransaccion.INGRESO,
            'tipo_ingreso': '',
            'tipo_deduccion': '',
            'fecha': '2026-11-01',
            'monto': '1500.00',
            'estado': Transaccion.EstadoTransaccion.PENDIENTE
        })
        self.assertFalse(form.is_valid())
        self.assertIn('tipo_ingreso', form.errors)

    def test_transaccion_form_deduccion_sin_tipo_deduccion(self):
        form = TransaccionForm(data={
            'empleado': self.empleado.id,
            'tipo_transaccion': Transaccion.TipoTransaccion.DEDUCCION,
            'tipo_ingreso': '',
            'tipo_deduccion': '',
            'fecha': '2026-11-01',
            'monto': '800.00',
            'estado': Transaccion.EstadoTransaccion.PENDIENTE
        })
        self.assertFalse(form.is_valid())
        self.assertIn('tipo_deduccion', form.errors)

    def test_transaccion_form_ingreso_valido(self):
        form = TransaccionForm(data={
            'empleado': self.empleado.id,
            'tipo_transaccion': Transaccion.TipoTransaccion.INGRESO,
            'tipo_ingreso': self.tipo_ingreso.id,
            'tipo_deduccion': '',
            'fecha': '2026-11-01',
            'monto': '2500.00',
            'estado': Transaccion.EstadoTransaccion.PENDIENTE
        })
        self.assertTrue(form.is_valid())

    def test_htmx_obtener_conceptos(self):
        client = Client()
        url = reverse('nomina:obtener_conceptos')
        resp = client.get(url, {'tipo_transaccion': 'Ingreso'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Bono Desempeño')

        resp2 = client.get(url, {'tipo_transaccion': 'Deducción'})
        self.assertEqual(resp2.status_code, 200)
        self.assertContains(resp2, 'Cooperativa')


class ContabilidadServiceTest(TestCase):
    @override_settings(
        CONTABILIDAD_WS_URL='https://api-contabilidad-jsamuel01.azurewebsites.net/api/v1/public/entradas-contables/lote',
        CONTABILIDAD_API_KEY='ws_test_key',
        CONTABILIDAD_AUXILIAR_ID=2,
        CONTABILIDAD_CUENTA_DB=71,
        CONTABILIDAD_CUENTA_CR=70,
    )
    @patch('nomina.services.requests.post')
    def test_envio_exitoso_lote_partida_doble(self, mock_post):
        mock_response = Mock(status_code=201)
        mock_response.json.return_value = {
            'mensaje': 'Asiento registrado correctamente.',
            'numeroAsiento': 42,
            'cantidad': 2,
            'totalDebitos': 25000.5,
            'totalCreditos': 25000.5,
            'entradas': [],
        }
        mock_post.return_value = mock_response

        resultado = enviar_asiento_contabilidad(
            'Asiento de Nominas correspondiente al periodo 2026-12-01 a 2026-12-15',
            Decimal('25000.50'),
            fecha_asiento=date(2026, 12, 8),
        )

        self.assertFalse(resultado['simulado'])
        self.assertEqual(resultado['id_asiento'], 42)
        mock_post.assert_called_once_with(
            'https://api-contabilidad-jsamuel01.azurewebsites.net/api/v1/public/entradas-contables/lote',
            json={
                'sistemaAuxiliarId': 2,
                'descripcion': 'Asiento de Nominas correspondiente al periodo 2026-12-01 a 2026-12-15',
                'fechaAsiento': '2026-12-08',
                'movimientos': [
                    {'cuentaContableId': 71, 'tipoMovimiento': 'DB', 'monto': 25000.5},
                    {'cuentaContableId': 70, 'tipoMovimiento': 'CR', 'monto': 25000.5},
                ],
            },
            headers={
                'X-Api-Key': 'ws_test_key',
                'Content-Type': 'application/json',
            },
            timeout=30,
        )

    @override_settings(
        CONTABILIDAD_WS_URL='https://api-contabilidad-jsamuel01.azurewebsites.net/api/v1/public/entradas-contables/lote',
        CONTABILIDAD_API_KEY='ws_test_key',
        CONTABILIDAD_AUXILIAR_ID=2,
        CONTABILIDAD_CUENTA_DB=71,
        CONTABILIDAD_CUENTA_CR=70,
    )
    @patch('nomina.services.requests.post')
    def test_error_api_formatea_mensaje_y_errores(self, mock_post):
        mock_response = Mock(status_code=400, text='raw error')
        mock_response.json.return_value = {
            'mensaje': 'El asiento no es válido.',
            'errores': [
                'La cuenta contable 71 no existe o no permite transacciones.',
                'La cuenta contable 70 no existe o no permite transacciones.',
            ],
        }
        mock_post.return_value = mock_response

        with self.assertRaises(ContabilidadServiceError) as ctx:
            enviar_asiento_contabilidad('Pago nómina', Decimal('1500.00'))

        mensaje_error = str(ctx.exception)
        self.assertIn('HTTP 400', mensaje_error)
        self.assertIn('El asiento no es válido.', mensaje_error)
        self.assertIn('La cuenta contable 71 no existe', mensaje_error)
        self.assertIn('La cuenta contable 70 no existe', mensaje_error)

    @override_settings(
        CONTABILIDAD_WS_URL='',
        CONTABILIDAD_AUXILIAR_ID=2,
        CONTABILIDAD_CUENTA_DB=71,
        CONTABILIDAD_CUENTA_CR=70,
    )
    def test_modo_simulacion_si_ws_url_vacia(self):
        resultado = enviar_asiento_contabilidad(
            'Nómina simulada',
            Decimal('1000.00'),
            fecha_asiento=date(2026, 12, 8),
        )
        self.assertTrue(resultado['simulado'])
        self.assertGreaterEqual(resultado['id_asiento'], 1001)
        self.assertEqual(len(resultado['payload']['movimientos']), 2)
