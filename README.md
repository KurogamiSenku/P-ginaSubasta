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

4. Crea las tablas y ejecuta la aplicación:

   ```powershell
   flask --app app init-db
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
- `models.py`: modelo de datos SQLAlchemy para vehículos.
- `templates/` y `static/`: interfaz y recursos web.
- `crisp_ml/`: documentación inicial para las fases de CRISP-ML(Q).

La portada solo muestra vehículos publicados en PostgreSQL. Al iniciar con una base vacía, el inventario presenta un mensaje de estado vacío; no se generan anuncios ficticios.

## Interfaz

Se utiliza Bootstrap 3.3.7 desde el CDN oficial de jsDelivr. Bootstrap 3.5 no es una versión publicada; 3.3.7 es la última versión de la rama 3.
