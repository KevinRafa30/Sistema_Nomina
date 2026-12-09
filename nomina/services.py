from datetime import date
from decimal import Decimal, ROUND_HALF_UP

import requests
from django.conf import settings
from django.db.models import Max

from .models import AsientoContable, Transaccion


class ContabilidadServiceError(Exception):
    """Error controlado al comunicarse con el Web Service de Contabilidad."""


def _extraer_id_asiento(data):
    """Extrae el número entero de asiento (`numeroAsiento`) desde la respuesta JSON."""
    if not isinstance(data, dict):
        return None

    candidatos = [data]
    if isinstance(data.get('data'), dict):
        candidatos.append(data['data'])

    for contenedor in candidatos:
        for clave in ('numeroAsiento', 'numero_asiento', 'id_asiento', 'idAsiento', 'id'):
            valor = contenedor.get(clave)
            if valor is not None and not isinstance(valor, bool) and str(valor).strip() != '':
                try:
                    return int(valor)
                except (TypeError, ValueError):
                    return None
    return None


def _extraer_mensaje_error(response):
    """Lee el formato de error `{ "mensaje": "...", "errores": ["..."] }` del WS de Contabilidad."""
    try:
        error_data = response.json()
    except ValueError:
        error_data = None

    if isinstance(error_data, dict):
        mensaje = str(error_data.get('mensaje') or '').strip()
        errores_raw = error_data.get('errores')
        errores = []
        if isinstance(errores_raw, list):
            errores = [str(item).strip() for item in errores_raw if item is not None and str(item).strip()]
        elif isinstance(errores_raw, str) and errores_raw.strip():
            errores = [errores_raw.strip()]

        if mensaje and errores:
            return f'{mensaje} Detalle: {"; ".join(errores)}'
        if mensaje:
            return mensaje
        if errores:
            return '; '.join(errores)

    detalle = (response.text or '').strip()[:300]
    return detalle or 'Sin detalle adicional.'


def _generar_id_simulado():
    """Genera un ID entero secuencial iniciando en 1001 para pruebas locales sin WS."""
    max_tx = Transaccion.objects.aggregate(max_id=Max('id_asiento'))['max_id'] or 0
    max_asiento = AsientoContable.objects.aggregate(max_id=Max('id_asiento_externo'))['max_id'] or 0
    max_actual = max(max_tx, max_asiento)
    return max(max_actual + 1, 1001)


def enviar_asiento_contabilidad(descripcion, monto_asiento, fecha_asiento=None):
    """
    Envía un asiento consolidado de partida doble al Web Service de Contabilidad
    (`POST /api/v1/public/entradas-contables/lote`).

    Si `settings.CONTABILIDAD_WS_URL` está vacía, ejecuta el modo simulación local
    devolviendo un ID secuencial (>= 1001) con `simulado=True`.
    """
    descripcion_limpia = (descripcion or '').strip()[:200]
    fecha_valor = fecha_asiento or date.today()
    fecha_iso = fecha_valor.isoformat() if hasattr(fecha_valor, 'isoformat') else str(fecha_valor)
    monto_normalizado = float(
        Decimal(str(monto_asiento)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    )

    payload = {
        'sistemaAuxiliarId': int(settings.CONTABILIDAD_AUXILIAR_ID),
        'descripcion': descripcion_limpia,
        'fechaAsiento': fecha_iso,
        'movimientos': [
            {
                'cuentaContableId': int(settings.CONTABILIDAD_CUENTA_DB),
                'tipoMovimiento': 'DB',
                'monto': monto_normalizado,
            },
            {
                'cuentaContableId': int(settings.CONTABILIDAD_CUENTA_CR),
                'tipoMovimiento': 'CR',
                'monto': monto_normalizado,
            },
        ],
    }

    url = (getattr(settings, 'CONTABILIDAD_WS_URL', '') or '').strip()
    if not url:
        id_simulado = _generar_id_simulado()
        return {
            'id_asiento': id_simulado,
            'simulado': True,
            'payload': payload,
        }

    api_key = (getattr(settings, 'CONTABILIDAD_API_KEY', '') or '').strip()
    headers = {
        'X-Api-Key': api_key,
        'Content-Type': 'application/json',
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except requests.RequestException as exc:
        raise ContabilidadServiceError(
            f'No se pudo conectar con el Web Service de Contabilidad: {exc}'
        ) from exc

    if response.status_code not in (200, 201):
        detalle = _extraer_mensaje_error(response)
        raise ContabilidadServiceError(
            f'El Web Service de Contabilidad devolvió HTTP {response.status_code}: {detalle}'
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise ContabilidadServiceError(
            'El Web Service de Contabilidad respondió sin un JSON válido.'
        ) from exc

    numero_asiento = _extraer_id_asiento(data)
    if numero_asiento is None:
        raise ContabilidadServiceError(
            'La respuesta del Web Service no incluyó un numeroAsiento numérico válido.'
        )

    return {
        'id_asiento': numero_asiento,
        'simulado': False,
        'payload': payload,
        'respuesta': data,
    }
