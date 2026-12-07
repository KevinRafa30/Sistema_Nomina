import requests
from django.conf import settings
from django.db.models import Max

from .models import AsientoContable, Transaccion


class ContabilidadServiceError(Exception):
    """Error controlado al comunicarse con el Web Service de Contabilidad."""


def _extraer_id_asiento(data):
    """Extrae el identificador numérico de asiento desde claves comunes en la respuesta JSON."""
    if not isinstance(data, dict):
        return None

    candidatos = [data]
    if isinstance(data.get('data'), dict):
        candidatos.append(data['data'])

    for contenedor in candidatos:
        for clave in ('id_asiento', 'idAsiento', 'id'):
            valor = contenedor.get(clave)
            if valor is not None and str(valor).strip() != '':
                try:
                    return int(valor)
                except (TypeError, ValueError):
                    return None
    return None


def _generar_id_simulado():
    """Genera un ID entero secuencial iniciando en 1001 para pruebas locales sin WS."""
    max_tx = Transaccion.objects.aggregate(max_id=Max('id_asiento'))['max_id'] or 0
    max_asiento = AsientoContable.objects.aggregate(max_id=Max('id_asiento_externo'))['max_id'] or 0
    max_actual = max(max_tx, max_asiento)
    return max(max_actual + 1, 1001)


def enviar_asiento_contabilidad(descripcion, monto_asiento):
    """
    Envía un asiento consolidado (Forma 2) al Web Service de Contabilidad.

    Si `settings.CONTABILIDAD_WS_URL` está vacía, ejecuta el modo simulación local
    devolviendo un ID secuencial (>= 1001) con `simulado=True`.
    """
    payload = {
        'descripcion': descripcion,
        'id_auxiliar': settings.CONTABILIDAD_AUXILIAR_ID,
        'cuenta_db': settings.CONTABILIDAD_CUENTA_DB,
        'cuenta_cr': settings.CONTABILIDAD_CUENTA_CR,
        'monto_asiento': float(monto_asiento),
    }

    url = (getattr(settings, 'CONTABILIDAD_WS_URL', '') or '').strip()
    if not url:
        id_simulado = _generar_id_simulado()
        return {
            'id_asiento': id_simulado,
            'simulado': True,
            'payload': payload,
        }

    try:
        response = requests.post(url, json=payload, timeout=15)
    except requests.RequestException as exc:
        raise ContabilidadServiceError(
            f'No se pudo conectar con el Web Service de Contabilidad: {exc}'
        ) from exc

    if response.status_code not in (200, 201):
        detalle = (response.text or '').strip()[:250]
        raise ContabilidadServiceError(
            f'El Web Service de Contabilidad devolvió HTTP {response.status_code}: {detalle}'
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise ContabilidadServiceError(
            'El Web Service de Contabilidad respondió sin un JSON válido.'
        ) from exc

    id_asiento = _extraer_id_asiento(data)
    if id_asiento is None:
        raise ContabilidadServiceError(
            'La respuesta del Web Service no incluyó un id_asiento numérico válido.'
        )

    return {
        'id_asiento': id_asiento,
        'simulado': False,
        'payload': payload,
        'respuesta': data,
    }
