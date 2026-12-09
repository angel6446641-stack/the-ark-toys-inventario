# The Ark Toys

Aplicación web cliente-servidor con Flask, Jinja, JavaScript nativo y PostgreSQL. La organización sigue el patrón MVC de Flask para una aplicación renderizada en el servidor.

## Estructura MVC

```text
backend/
  app.py                 Configuración y fábrica de Flask
  controllers.py         Controladores HTTP
  models/
    database.py          Conexión a PostgreSQL
    repositories.py      Consultas y operaciones de persistencia
frontend/
  templates/             Vistas HTML/Jinja
  static/
    css/                 Estilos del cliente
    js/                  JavaScript nativo del cliente
app.py                   Punto de entrada
requirements.txt         Dependencias de Python
```

Las vistas están en `frontend/templates`; los controladores reciben las peticiones, aplican validaciones de entrada y preparan las respuestas; los modelos/repositorios concentran las consultas SQL y las operaciones de persistencia. `backend/app.py` configura la aplicación y registra las rutas.

## Ejecución

Activa el entorno virtual, instala `requirements.txt` si hace falta y ejecuta desde la raíz:

```bash
python app.py
```

Luego abre `http://localhost:5000`. Flask entrega las vistas y recursos estáticos al navegador. La conexión a PostgreSQL está configurada en `backend/models/database.py`.
