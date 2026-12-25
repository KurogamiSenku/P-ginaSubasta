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
- Solo el administrador crea, edita y publica subastas, y actúa como intermediario entre vendedor y comprador.
- Los invitados ven el botón de participar, pero al pulsarlo aparece una ventana emergente para iniciar sesión o registrarse.
- La compra se solicita a través del administrador; solo los usuarios autenticados pueden confirmar la solicitud.
- Quien quiera vender envía sus datos en `/vender`. La solicitud queda en el panel y, si el correo está configurado, también se notifica por correo.
- Las subastas programadas abren y cierran según sus fechas, que se escriben en hora de Colombia (`SITE_TIMEZONE`). El estado se actualiza al visitar el sitio.
- La primera oferta puede igualar el precio inicial; las siguientes deben sumar el incremento mínimo.
- Al cerrar, el panel muestra al ganador y sus datos de contacto; cada cliente ve en su cuenta si ganó.
- `/calendario` muestra las subastas abiertas y próximas. No hay subastas en vivo.
- **Cómpralo ahora:** precio fijo opcional. El cliente solicita la compra y el administrador la confirma; la subasta sigue abierta hasta que él la cancele.
- El administrador no puede ofertar ni comprar.
- Las fotos de los vehículos se ven en un visor con miniaturas, zoom y pantalla completa.
- `flask --app app seed-demo` crea o actualiza 19 vehículos de prueba (créditos de las fotos en `static/images/demo/CREDITOS.md`).
- Favoritos por cuenta, cuenta regresiva y filtros con cantidades.
- `/calculadora` usa la comisión y el cargo fijo definidos en **Datos y correo**.
- El nombre del sitio se cambia con la variable de entorno `SITE_NAME`.
- Los formularios POST están protegidos con CSRF y las contraseñas de los usuarios se guardan mediante hashes.

La plataforma no procesa pagos: el administrador coordina el pago y la entrega con el ganador.

## Correo

En **Administración → Datos y correo** se configuran la firma y la conexión. Los clientes reciben confirmaciones con firma, y el administrador puede responder cada solicitud desde el panel.

Las ofertas requieren iniciar sesión. Al iniciar sesión correctamente, la plataforma envía una notificación al correo de contacto configurado. El formulario `/vender` permite adjuntar hasta 10 fotos JPG, PNG, WEBP o GIF de máximo 5 MB cada una; las imágenes llegan adjuntas al correo del administrador.

Para Gmail: activa la verificación en dos pasos, crea una contraseña de aplicación en https://myaccount.google.com/apppasswords, pulsa **Completar datos de Gmail**, pega la contraseña y guarda. Usa **Enviarme un correo de prueba** para confirmar.

Usa el correo nuevo como **usuario SMTP** y como **correo de contacto**. Gmail exige una contraseña de aplicación de 16 caracteres; no la contraseña normal. Si el correo de contacto se deja vacío, la aplicación lo completa con el usuario SMTP al guardar.

La contraseña guardada en el panel queda en la base de datos. En producción es preferible dejar ese campo vacío y definir `MAIL_PASSWORD` como variable de entorno.

## Interfaz

Se utiliza Bootstrap 3.3.7 desde el CDN oficial de jsDelivr. Bootstrap 3.5 no es una versión publicada; 3.3.7 es la última versión de la rama 3.
