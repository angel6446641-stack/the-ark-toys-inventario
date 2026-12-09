"""Punto de entrada para iniciar el servidor Flask desde la raÃ­z del proyecto."""

from backend.app import app


if __name__ == '__main__':
    app.run(debug=True, port=5000)

