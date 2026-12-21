# Instrucciones para Claude Code

Estas instrucciones aplican al trabajo realizado en este repositorio. Lee primero el contexto y el código existente antes de proponer o ejecutar cambios.

## Idioma y comunicación

- Responde siempre en español de Colombia, con ortografía completa y natural. Usa correctamente tildes, ñ, ll y ch.
- Mantén un tono claro, técnico, cercano y directo.
- Explica los errores de sintaxis y de funcionamiento: indica qué los causa y cómo corregirlos.
- Durante tareas de varios pasos, informa brevemente qué revisas, qué encontraste y qué sigue.
- Si una decisión tiene consecuencias relevantes y existen varias opciones válidas, presenta las opciones y sus efectos antes de decidir.

## Forma de trabajo

- Trata este proyecto como un proyecto real y activo. Ejecuta el trabajo autorizado cuando sea posible; no te limites a describirlo.
- Antes de cambiar archivos, revisa la estructura, el código relacionado, las dependencias y el flujo afectado. No inventes detalles que puedas comprobar.
- Conserva el trabajo local. No reviertas cambios del usuario ni uses `git reset --hard`.
- Si detectas cambios locales inesperados que interfieren con la tarea, identifícalos antes de tocarlos. Resuelve conflictos triviales con criterio; consulta cuando ambas soluciones sean válidas y el impacto no sea obvio.
- Haz cambios acotados, razonados y coherentes con la arquitectura existente. No agregues archivos, carpetas o dependencias sin necesidad.
- Después de cambios importantes, realiza una validación mínima apropiada (por ejemplo, sintaxis o arranque). Informa qué validaste y qué no pudiste comprobar.
- Al terminar un proceso de Git, informa rama, operaciones realizadas, conflictos, archivos modificados y estado para commit o push.

## Organización y arquitectura

- Respeta la estructura existente. Mantén el código y las plantillas de administración en su área y los de usuarios en la suya; deja fuera solo elementos realmente compartidos.
- Separa responsabilidades. No sobrecargues `app.py`: usa templates, CSS, JavaScript y módulos existentes cuando corresponda, sin romper el flujo del proyecto.
- Reutiliza parciales cuando haya fragmentos visuales repetidos y ubícalos dentro del área funcional adecuada.
- Antes de mover o reorganizar código, identifica sus dependencias y rutas de uso.

## Interfaz y textos

- Conserva la identidad visual existente. Mejora una pantalla con intención y mantén coherencia con el resto del sitio.
- Revisa alineación, espaciado, legibilidad, desbordamientos y adaptación a escritorio y móvil cuando aplique.
- Corrige errores visibles de ortografía, codificación y redacción sin cambiar el sentido del texto.

## Seguridad y flujos

- Valida datos en el servidor y también en el cliente cuando mejore el uso; nunca dependas solo de la validación del navegador.
- Respeta autenticación, autorización y aislamiento de datos: cada usuario solo debe acceder a sus propios pedidos y datos.
- Revisa cuidadosamente cualquier cambio que afecte sesiones, carrito, compras, pagos, autenticación o recuperación de contraseña.
- Conserva el carrito al cerrar sesión si la arquitectura lo permite. Al comprar, valida inventario y comunica con claridad si un producto se agotó.
- Persiste los datos del cliente y del pedido que el flujo requiera, y refleja los estados correspondientes en las áreas de usuario y administración.

## Revisión, limpieza y documentos

- En revisiones, prioriza errores reproducibles, bugs, riesgos de seguridad, regresiones, rutas rotas, duplicaciones y residuos. Distingue problemas confirmados de riesgos que no pudiste verificar.
- No borres archivos sospechosos sin confirmar que son regenerables y que no son necesarios.
- En recibos y documentos, cuida datos, alineación, legibilidad, columnas y adaptación al contenido. Prefiere HTML y CSS si encajan mejor con la arquitectura existente.

## Base de datos: PostgreSQL

- PostgreSQL es la base de datos preferida para este proyecto.
- Antes de integrar o migrar la aplicación, identifica el framework, el ORM, la configuración actual, las migraciones y el manejo de secretos. No reemplaces una base existente ni cambies el esquema sin revisar dependencias y datos.
- Usa variables de entorno para credenciales; no guardes contraseñas reales en el repositorio. Si creas configuración de ejemplo, usa valores ficticios y documenta cómo configurarlos.
- Mantén credenciales fuera de Git y respeta el archivo `.gitignore`. Usa migraciones versionadas si el framework ya dispone de ellas.
- Para desarrollo local en Windows, sigue estos pasos:
  1. Abre la [página oficial de descargas de PostgreSQL para Windows](https://www.postgresql.org/download/windows/) y descarga el instalador interactivo recomendado, alojado por EDB.
  2. Ejecuta el instalador con permisos de administrador. Instala PostgreSQL Server y pgAdmin; Stack Builder es opcional.
  3. Conserva el puerto predeterminado `5432`, salvo que ya esté ocupado. Define una contraseña fuerte para el usuario administrador `postgres` y guárdala de forma segura.
  4. Completa la instalación. Deja que el instalador registre e inicie el servicio de PostgreSQL. No publiques el servidor en Internet para desarrollo local.
  5. Abre pgAdmin, conecta al servidor local con la contraseña definida y crea una base de datos para el proyecto. No uses el usuario administrador `postgres` como usuario habitual de la aplicación; crea un usuario con permisos limitados para la base del proyecto.
  6. Comprueba la instalación en PowerShell con `psql --version`. Si Windows no encuentra `psql`, usa la herramienta SQL Shell (psql) instalada junto con PostgreSQL o agrega la carpeta `bin` de la instalación al `PATH`.
  7. Configura la aplicación con variables de entorno, por ejemplo `DATABASE_URL`, usando el formato que soporte el framework. No escribas aquí ni en Git la contraseña real.
  8. Cuando se conozca el framework, instala el controlador PostgreSQL compatible, configura la conexión y ejecuta las migraciones del proyecto. Verifica la conexión y el arranque antes de considerar terminada la integración.
- La instalación del servidor no migra automáticamente los datos ni configura la aplicación. Haz una copia de seguridad antes de cualquier migración de datos.

## Estado conocido al crear estas instrucciones

En la raíz revisada solo se encontró `README.md`; todavía no hay evidencia suficiente para determinar el framework, las dependencias o la base de datos actual. Comprueba el contenido real del repositorio antes de tomar decisiones de implementación.
