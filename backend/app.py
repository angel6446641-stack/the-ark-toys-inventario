"""Configuración y creación de la aplicación Flask (capa de aplicación)."""

from pathlib import Path

from flask import Flask

from .controllers import main, utility_processor


ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / 'frontend'


def create_app():
    app = Flask(
        __name__,
        template_folder=str(FRONTEND_DIR / 'templates'),
        static_folder=str(FRONTEND_DIR / 'static'),
    )
    app.secret_key = 'clave_secreta_para_desarrollo_ark_toys'
    app.context_processor(utility_processor)
    app.register_blueprint(main)
    return app


app = create_app()
