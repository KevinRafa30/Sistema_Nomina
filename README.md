# Sistema de Gestión de Nóminas e Interfaz

Sistema web de administración de nóminas desarrollado para la asignatura **Nómina e Interfaz** de la **Universidad APEC**. El proyecto implementa una arquitectura híbrida (**Tecnología Open Source + Tecnología Propietaria**) preparada para interoperar con el Sistema de Contabilidad mediante Servicios Web (JSON / HTTP POST).

---

## Guía Rápida después de hacer `git pull`

> **Importante — NO editar `core/settings.py` para cambiar el servidor de SQL Server:**
> A partir de esta actualización, `core/settings.py` carga la configuración dinámicamente con `python-dotenv` (`load_dotenv(BASE_DIR / '.env')`) desde un archivo local **`.env`** que está excluido en `.gitignore`. Así cada miembro del equipo apunta a su propia instancia de SQL Server sin provocar conflictos en Git.

### 1. Crear el archivo `.env` en la raíz del proyecto
Crea un archivo llamado `.env` junto a `manage.py` (puedes copiar `.env.example` como base) con el siguiente contenido ajustando `DB_HOST` a tu equipo:

```env
DB_NAME=SistemaNominaDB
DB_HOST=HPMR16  # (o .\SQLEXPRESS según la instancia local de cada equipo)
CONTABILIDAD_WS_URL=
CONTABILIDAD_AUXILIAR_ID=2
CONTABILIDAD_CUENTA_DB=71
CONTABILIDAD_CUENTA_CR=70
```

> **Nota sobre SQL Server:** el proyecto mantiene `'ENGINE': 'mssql'`, `'driver': 'ODBC Driver 17 for SQL Server'` y `'trusted_connection': 'yes'`. Asegúrate de tener creada la base de datos `SistemaNominaDB` y el **Microsoft ODBC Driver 17 for SQL Server** instalado en tu equipo.

### 2. Comandos exactos para correr el proyecto tras `git pull`

1. **Activar el entorno virtual (`.venv`)** en Windows PowerShell:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
   .\.venv\Scripts\Activate.ps1
   ```
   *(Si es tu primera vez clonando el repositorio, créalo antes con `python -m venv .venv`.)*

2. **Instalar / actualizar dependencias** (incluye `python-dotenv` y `requests` en `requirements.txt`):
   ```powershell
   pip install -r requirements.txt
   ```
   *(Si tu entorno virtual aún no tiene el conector de SQL Server instalado, ejecuta también `pip install mssql-django pyodbc`.)*

3. **Aplicar las nuevas migraciones en SQL Server Express:**
   ```powershell
   python manage.py migrate
   ```
   Esto aplicará las migraciones `0002_empleado_estado_tipodeduccion_porcentaje_and_more` y `0003_asientocontable_id_asiento_externo_and_more` sobre `SistemaNominaDB`.

4. **Iniciar el servidor de desarrollo:**
   ```powershell
   python manage.py runserver
   ```
   Abre `http://127.0.0.1:8000/` en tu navegador (redirige automáticamente a `/nomina/empleados/`).

---

## Alcance Funcional y Mejoras Implementadas

### 1. Empleados y Catálogos (`TipoIngreso`, `TipoDeduccion` y `Empleado`)
- **Gestión de Empleados (`/nomina/empleados/`):**
  - Campos: `id`, `cedula`, `nombre`, `departamento` (opcional), `puesto` (opcional), `salario_mensual` (> 0), `id_nomina` y `estado` (Activo/Inactivo).
  - El botón **Alternar** ahora actualiza el campo real `Empleado.estado` en base de datos.
  - **Normalización de cédula dominicana:** `EmpleadoForm.clean_cedula` valida la cédula con Módulo 10 / Luhn (`nomina/validators.py`) y la normaliza automáticamente al formato `000-0000000-0` antes de validar unicidad, evitando duplicados con o sin guiones.
- **Tipos de Ingresos (`/nomina/tipos-ingreso/`) y Tipos de Deducciones (`/nomina/tipos-deduccion/`):**
  - Se incorporó el campo `porcentaje` (`DecimalField(max_digits=5, decimal_places=2)`) en ambos modelos y formularios.
  - Cuando `depende_de_salario` está activado, `porcentaje` es obligatorio (entre `0.01` y `100.00`); cuando está desactivado, el formulario lo oculta y lo limpia automáticamente a `None`.

### 2. Registro y Consulta de Transacciones (`/nomina/transacciones/`)
- **Cálculo automático por salario:** al seleccionar un empleado y un concepto con `depende_de_salario = True`, el formulario calcula automáticamente `monto = round(salario_mensual * porcentaje / 100, 2)` tanto en el navegador (dejando el campo en solo lectura) como en la validación de `TransaccionForm.clean()`. Para conceptos fijos (`depende_de_salario = False`), el monto permanece manual y editable.
- **Conceptos dinámicos vía HTMX (`/nomina/obtener-conceptos/`):** renderiza el partial `nomina/templates/nomina/transacciones/partials/opciones_concepto.html` con estilos de Material Dashboard filtrando únicamente conceptos activos (`estado=True`). Al editar una transacción o ante errores de validación POST, los conceptos y el valor seleccionado se precargan correctamente.
- **Consulta por criterios combinables:** `transacciones_list` permite filtrar por `empleado`, `tipo_transaccion` (`Ingreso` / `Deducción`), `concepto`, `estado` (`Pendiente` / `Procesada` / `Cancelada`), `fecha_desde` y `fecha_hasta`, con botones **Filtrar** y **Limpiar**.
- **Tarjetas KPI dinámicas:** en la parte superior del listado se calculan en tiempo real sobre el queryset filtrado: **Total Ingresos**, **Total Deducciones**, **Neto a Pagar** (`total_ingresos - total_deducciones`) y **Transacciones** (cantidad).
- **Control de contabilización:** el listado muestra la columna **ID Asiento** (`#ID` si fue contabilizada o `Pendiente / null` si aún no lo está). Una vez que una transacción tiene `id_asiento`, se bloquea su edición y cambio de estado tanto en interfaz (`Contabilizada`) como en las vistas `transaccion_update` y `transaccion_toggle_estado`.

### 3. Módulo de Contabilización y Asientos Contables (`/nomina/contabilizacion/`)
- **Flujo anti-duplicados:** `contabilizacion_view` filtra por `fecha_desde` y `fecha_hasta` mostrando exclusivamente las transacciones **no canceladas** con `id_asiento = null` (si no se indican fechas, muestra todas las pendientes), calculando `total_ingresos`, `total_deducciones`, `monto_neto` y `cantidad_pendientes`.
- **Parámetros oficiales del catálogo de Contabilidad (Forma 2):** integrados por defecto en `core/settings.py` y mostrados en la barra de acción antes de contabilizar:
  - **Auxiliar (`CONTABILIDAD_AUXILIAR_ID`):** `2` (Nómina)
  - **Cuenta Débito (`CONTABILIDAD_CUENTA_DB`):** `71` — *Gastos de Nómina Empresa*
  - **Cuenta Crédito (`CONTABILIDAD_CUENTA_CR`):** `70` — *Salarios y Sueldos Empleados*
  - **Payload JSON enviado por `nomina/services.py` (`enviar_asiento_contabilidad`):**
    ```json
    {
      "descripcion": "Asiento de Nominas correspondiente al periodo YYYY-MM-DD a YYYY-MM-DD",
      "id_auxiliar": 2,
      "cuenta_db": 71,
      "cuenta_cr": 70,
      "monto_asiento": 58278.0
    }
    ```
- **Qué ocurre al pulsar `Contabilizar` (`POST /nomina/contabilizacion/procesar/`):**
  1. Se valida que existan transacciones pendientes en el rango y que `monto_neto > 0`.
  2. Se invoca `enviar_asiento_contabilidad(descripcion, monto_neto)` en `nomina/services.py`.
  3. Dentro de `transaction.atomic()`:
     - Se estampa `id_asiento` con el ID devuelto en todas las transacciones incluidas y se cambia su estado a `Procesada` (desaparecen automáticamente de la bandeja de pendientes).
     - Se insertan las dos líneas del asiento consolidado en `AsientoContable` (`DB` cuenta `71 - Gastos de Nomina Empresa` y `CR` cuenta `70 - Salarios y Sueldos Empleados`, con `id_asiento_externo` y estado `Simulado` o `Enviado`).
  4. La tabla inferior **Historial de Asientos Contabilizados** muestra todos los movimientos y verifica automáticamente el **Cuadre Contable (`Total DB == Total CR`)**.
- **Modo Simulación Local vs. Conexión Real al Web Service:**
  - Mientras `CONTABILIDAD_WS_URL` esté vacía en `.env`, la pantalla muestra el indicador azul **Modo Simulación Local** y `nomina/services.py` devuelve un ID entero secuencial iniciando en `1001` (`simulado=True`) para probar todo el ciclo end-to-end sin depender de la API externa.
  - Cuando el equipo de Contabilidad publique la URL del Web Service en la nube, solo hay que colocarla en `CONTABILIDAD_WS_URL` dentro de `.env` (el badge cambiará a verde **WS Conectado**) y confirmar en `nomina/services.py` los nombres exactos de las claves JSON del payload y la respuesta (actualmente acepta `id_asiento`, `idAsiento` o `id`).

---

## Stack Tecnológico (Enfoque Híbrido)

- **Capa Open Source:**
  - **Backend:** Python 3.x con Django 6.1.2, `python-dotenv` y `requests`.
  - **Interactividad Dinámica:** HTMX (carga asíncrona de conceptos activos sin recargar la página).
  - **Interfaz de Usuario:** Material Dashboard Free de Creative Tim (Bootstrap 5, HTML5, CSS3, Material Icons).
- **Capa Propietaria:**
  - **Motor de Base de Datos:** Microsoft SQL Server Express (`SistemaNominaDB`).
  - **Conector de Datos:** Microsoft ODBC Driver 17 for SQL Server, `mssql-django` y `pyodbc`.

---

## Estructura del Proyecto

```text
Sistema_Nomina/
├── core/                         # Configuración principal de Django (settings, urls, wsgi)
├── nomina/                       # Aplicación principal de nómina
│   ├── migrations/               # Migraciones (0001 inicial, 0002 estado/porcentaje, 0003 contabilización)
│   ├── templates/nomina/         # Vistas HTML Material Dashboard
│   │   ├── asientos/             # contabilizar.html (bandeja de pendientes, envío e historial)
│   │   ├── deducciones/          # list.html y form.html
│   │   ├── empleados/            # list.html y form.html
│   │   ├── ingresos/             # list.html y form.html
│   │   ├── transacciones/        # list.html, form.html y partials/opciones_concepto.html
│   │   └── base.html             # Plantilla base con sidebar y mensajes
│   ├── forms.py                  # Formularios y validaciones de negocio (cédula, porcentaje, monto)
│   ├── models.py                 # Empleado, TipoIngreso, TipoDeduccion, Transaccion, AsientoContable
│   ├── services.py               # Cliente HTTP / Modo simulación local para el WS de Contabilidad
│   ├── urls.py                   # Rutas de módulos, contabilización y endpoint HTMX
│   ├── validators.py             # Validación de cédula dominicana (Módulo 10 / Luhn)
│   └── views.py                  # Controladores CRUD, consulta multicriterio y contabilización
├── static/                       # Archivos estáticos de Material Dashboard (css, js, img, fonts)
├── .env.example                  # Plantilla de variables de entorno de referencia
├── .gitignore                    # Exclusiones de Git (incluye .env, .venv/, db.sqlite3)
├── manage.py                     # Administrador de comandos de Django
├── requirements.txt              # Dependencias Python del proyecto
└── README.md                     # Documentación general
```

---

## Rutas Principales de la Aplicación

| Módulo | Ruta |
| :--- | :--- |
| Empleados | `/nomina/empleados/` |
| Tipos de Ingresos | `/nomina/tipos-ingreso/` |
| Tipos de Deducciones | `/nomina/tipos-deduccion/` |
| Transacciones (Registro y Consulta) | `/nomina/transacciones/` |
| Contabilización y Asientos Contables | `/nomina/contabilizacion/` |
| Endpoint HTMX de Conceptos | `/nomina/obtener-conceptos/` |

---

## Instalación Inicial desde Cero (Clonado Nuevo)

```powershell
git clone https://github.com/KevinRafa30/Sistema_Nomina.git
cd Sistema_Nomina
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Crear .env a partir de .env.example y ajustar DB_HOST
python manage.py migrate
python manage.py runserver
```

---

## Estándares de Trabajo en Git

Para mantener la trazabilidad de los cambios en el repositorio, se sigue la regla de **commits atómicos individuales por archivo modificado**, utilizando mensajes concisos en español:
- `feat(archivo): descripción` para nuevas características.
- `fix(archivo): descripción` para corrección de errores.
- `docs(archivo): descripción` para cambios en documentación.
- `style(archivo): descripción` para estilos o maquetación.
