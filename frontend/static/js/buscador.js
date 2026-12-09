document.addEventListener('DOMContentLoaded', function () {
    const inputBuscador = document.getElementById('inputBuscador');
    const tabla = document.getElementById('tablaFiltrable');

    if (inputBuscador && tabla) {
        const filas = tabla.querySelectorAll('tbody tr');

        inputBuscador.addEventListener('keyup', function () {
            const textoBusqueda = inputBuscador.value.toLowerCase().trim();

            filas.forEach(function (fila) {
                // Ignorar la fila vacía de "Aún no hay registros"
                if (fila.cells.length === 1) return;

                const contenidoFila = fila.textContent.toLowerCase();
                if (contenidoFila.includes(textoBusqueda)) {
                    fila.style.display = '';
                } else {
                    fila.style.display = 'none';
                }
            });
        });
    }
});
// Mostrar / Ocultar Contraseña en Login y Registro
document.addEventListener('DOMContentLoaded', function () {
    const botonesOjo = document.querySelectorAll('.toggle-password');

    botonesOjo.forEach(function (boton) {
        boton.addEventListener('click', function () {
            const targetId = this.getAttribute('data-target');
            const inputPass = document.getElementById(targetId);

            if (inputPass) {
                if (inputPass.type === 'password') {
                    inputPass.type = 'text';
                    this.textContent = '🙈';
                } else {
                    inputPass.type = 'password';
                    this.textContent = '👁️';
                }
            }
        });
    });
});
// Validación visual global de Bootstrap 5 para formularios con clase .needs-validation
document.addEventListener('DOMContentLoaded', function () {
    const forms = document.querySelectorAll('.needs-validation');
    Array.from(forms).forEach(function (form) {
        form.addEventListener('submit', function (event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        }, false);
    });
});
