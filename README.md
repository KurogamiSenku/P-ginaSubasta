# A Better Bid

Plataforma web en español para explorar vehículos de subasta. La aplicación está construida con Flask y PostgreSQL, y sirve una interfaz adaptable con Bootstrap 3.

## Requisitos

- Python 3.10 o posterior
- PostgreSQL 13 o posterior

## Puesta en marcha

1. Crea y activa un entorno virtual:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Instala las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

3. Crea una base de datos PostgreSQL llamada `a_better_bid` y configura la URL de conexión para tu servidor local:

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://postgres:TU_CONTRASENA_CODIFICADA@localhost:5432/a_better_bid?connect_timeout=10"
   ```


   Sustituye `TU_CONTRASENA_CODIFICADA` por la contraseña codificada para URL; por ejemplo, codifica `+` como `%2B`. No guardes contraseñas en el README ni en archivos versionados.

   Ejecuta los pasos siguientes en la misma ventana de PowerShell para conservar `DATABASE_URL`.

4. Aplica la migración de la base de datos. Funciona tanto con una base nueva como con la tabla `vehicles` creada por la versión inicial:

   ```powershell
   flask --app app db upgrade
   ```

5. Crea el primer administrador desde la terminal; el comando solicita el correo, nombre y contraseña de forma interactiva:

   ```powershell
   flask --app app create-admin
   ```

   

6. Inicia el sitio:

   ```powershell
   python app.py
   ```

   Abre http://127.0.0.1:5000.

Para ejecutar las pruebas de las rutas y el inventario:

```powershell
python -m unittest discover -s tests
```

También puedes usar `.env.example` como referencia para las variables de entorno. La aplicación no carga credenciales desde archivos `.env`; establece `DATABASE_URL` y una `SECRET_KEY` segura en el entorno antes de desplegarla.

## Estructura

- `app.py`: aplicación Flask, rutas y comando de inicialización.
- `models.py`: usuarios, vehículos, subastas y ofertas.
- `auth.py`, `auctions.py` y `admin.py`: autenticación, publicación/ofertas y moderación.
- `migrations/`: migraciones de esquema con Flask-Migrate.
- `templates/` y `static/`: interfaz y recursos web.
- `crisp_ml/`: documentación inicial para las fases de CRISP-ML(Q).

## Funcionalidades

- Registro, inicio y cierre de sesión; el registro público nunca puede crear administradores.
- Cada cuenta puede comprar y vender; los vendedores envían vehículos para revisión antes de publicarlos.
- El panel de administración permite aprobar o rechazar subastas y consultar las cuentas registradas.
- Las subastas aceptan ofertas con incremento mínimo definido por el vendedor. No se puede ofertar en una subasta propia ni fuera del plazo.
- El panel personal reúne subastas del vendedor e historial de ofertas del comprador.
- Los formularios POST están protegidos con CSRF y las contraseñas se guardan mediante hashes.
- El administrador puede publicar subastas, cargar una galería de imágenes y personalizar sus datos profesionales y SMTP.
- Los visitantes pueden explorar y abrir vehículos sin iniciar sesión. Para ofertar o contactar al administrador deben registrarse.
- La sección de subastas en vivo informa que el acceso será por invitación; la transmisión en vivo no está implementada.

La plataforma no procesa pagos ni adjudica automáticamente un vehículo al cerrar la subasta. Al iniciar con una base vacía, el inventario presenta un mensaje de estado vacío; no se generan anuncios ficticios.

## Interfaz

Se utiliza Bootstrap 3.3.7 desde el CDN oficial de jsDelivr. Bootstrap 3.5 no es una versión publicada; 3.3.7 es la última versión de la rama 3.
