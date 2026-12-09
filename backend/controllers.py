from pathlib import Path
import os
import re

import psycopg2
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from .models import repositories

import smtplib
from email.mime.text import MIMEText
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature


ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / 'frontend'
main = Blueprint('main', __name__)


def utility_processor():
    def url_with_timestamp(endpoint, **values):
        if endpoint == 'static':
            filename = values.get('filename')
            if filename:
                file_path = os.path.join(FRONTEND_DIR / 'static', filename)
                if os.path.exists(file_path):
                    values['q'] = int(os.path.getmtime(file_path))
        return url_for(endpoint, **values)
    return dict(url_with_timestamp=url_with_timestamp)

import os
from werkzeug.utils import secure_filename

EXTENSIONES_PERMITIDAS = {'png', 'jpg', 'jpeg', 'webp'}

def archivo_permitido(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in EXTENSIONES_PERMITIDAS

# Credenciales de Google para envío de verificación
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

def enviar_correo_verificacion(email_destino, nombre):
    serializer = URLSafeTimedSerializer(current_app.secret_key)
    token = serializer.dumps(email_destino, salt='verificacion-email-arktoys')
    enlace = url_for('main.confirmar_email', token=token, _external=True)

    cuerpo_html = f"""
    <div style="font-family: Arial, sans-serif; background-color: #0a0b10; color: #ffffff; padding: 30px; border-radius: 10px;">
        <h2 style="color: #00b4d8;">📦 THE ARK TOYS</h2>
        <p>Hola <strong>{nombre}</strong>,</p>
        <p>Tu cuenta de personal ha sido creada. Para activar tu acceso al sistema de inventario, confirma tu correo electrónico haciendo clic en el siguiente botón:</p>
        <a href="{enlace}" style="display: inline-block; background-color: #7b2cbf; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; margin: 15px 0;">✅ Verificar mi Correo</a>
        <p style="color: #94a3b8; font-size: 12px;">Este enlace expirará en 24 horas.</p>
    </div>
    """

    msg = MIMEText(cuerpo_html, 'html')
    msg['Subject'] = 'Verifica tu cuenta de personal - The Ark Toys'
    msg['From'] = GMAIL_USER
    msg['To'] = email_destino

    with smtplib.SMTP_SSL("smtp" + "." + "gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)



@main.route('/')
def index():
    if 'usuario_id' not in session:
        return redirect(url_for('main.login'))
    total_productos, total_unidades, alertas_stock = repositories.obtener_datos_dashboard()
    return render_template(
        'dashboard.html', total_productos=total_productos,
        total_unidades=total_unidades, alertas_stock=alertas_stock,
    )


@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        try:
            usuario = repositories.buscar_usuario(username)
            if usuario:
                id_usuario, db_username, password_hash, nombre_completo, id_rol, email_verificado, activo = usuario
                if check_password_hash(password_hash, password):
                    if not activo:
                        flash('Tu cuenta ha sido deshabilitada por la administración. Contacta al dueño.', 'error')
                        return redirect(url_for('main.login'))
                    if not email_verificado:
                        flash('Debes verificar tu correo electrónico desde el enlace enviado a tu Gmail antes de ingresar.', 'error')
                        return redirect(url_for('main.login'))

                    session.update({
                        'usuario_id': id_usuario, 'username': db_username,
                        'nombre': nombre_completo, 'rol_id': id_rol,
                    })
                    return redirect(url_for('main.index'))
                flash('Contraseña incorrecta. Verifica tus datos.', 'error')    
            else:
                flash('El nombre de usuario no se encuentra registrado.', 'error')
        except Exception as error:
            flash(f'Error en el protocolo de autenticación: {error}', 'error')
    return render_template('login.html')


@main.route('/logout')
def logout():
    session.clear()
    flash('Sesión finalizada correctamente.', 'success')
    return redirect(url_for('main.login'))


@main.route('/registro', methods=['GET', 'POST'])
def registro_usuario():
    if session.get('rol_id') != 1:
        flash('Acceso restringido al Administrador.', 'error')
        return redirect(url_for('main.index'))

    if request.method == 'POST':
        nombre_completo = request.form['nombre_completo'].strip()
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        celular = request.form['celular'].strip()
        password = request.form['password']
        id_rol = request.form['id_rol']

        # Validaciones Regex (incluyendo celular de 8 dígitos en Bolivia o formato internacional)
        if not re.match(r"^(\+591\s?)?[67]\d{7}$", celular):
            flash('Formato de celular inválido. Usa un número válido (ej. 70012345 o +591 70012345).', 'error')
            return redirect(url_for('main.registro_usuario'))

        # ... (Mantener tus validaciones existentes de nombre, username, email, password y contraseña única) ...

        try:
            password_hash = generate_password_hash(password)
            repositories.crear_usuario(username, email, password_hash, nombre_completo, id_rol, celular)
            
            # Enviar correo de verificación vía Google
            try:
                enviar_correo_verificacion(email, nombre_completo)
                flash(f'¡Usuario creado! Se envió un enlace de verificación a {email}.', 'success')
            except Exception as mail_err:
                flash(f'Usuario creado, pero no se pudo enviar el correo de Google ({mail_err}). Revisa la configuración SMTP.', 'error')
                
            return redirect(url_for('main.registro_usuario'))
        except psycopg2.errors.UniqueViolation:
            flash('El nombre de usuario o correo ya están registrados.', 'error')
        except Exception as e:
            flash(f'Error al registrar: {e}', 'error')

    roles_db = repositories.obtener_roles()
    usuarios_db = repositories.obtener_usuarios()
    return render_template('registro.html', roles=roles_db, usuarios=usuarios_db)


@main.route('/confirmar-email/<token>')
def confirmar_email(token):
    serializer = URLSafeTimedSerializer(current_app.secret_key)
    try:
        email = serializer.loads(token, salt='verificacion-email-arktoys', max_age=86400)
        repositories.verificar_email_usuario(email)
        flash('¡Correo verificado con éxito! Ya puedes iniciar sesión en el sistema.', 'success')
    except SignatureExpired:
        flash('El enlace de verificación ha expirado. Solicita al Administrador uno nuevo.', 'error')
    except BadSignature:
        flash('Enlace de verificación inválido.', 'error')
    return redirect(url_for('main.login'))


@main.route('/usuarios/toggle-estado/<int:id_usuario>', methods=['POST'])
def toggle_estado_usuario(id_usuario):
    if session.get('rol_id') != 1:
        flash('Acceso denegado.', 'error')
        return redirect(url_for('main.index'))

    if id_usuario == session.get('usuario_id'):
        flash('No puedes deshabilitar tu propia cuenta de Administrador mientras estás conectado.', 'error')
        return redirect(url_for('main.registro_usuario'))

    repositories.alternar_estado_usuario(id_usuario)
    flash('Estado de acceso del empleado actualizado correctamente.', 'success')
    return redirect(url_for('main.registro_usuario'))

@main.route('/usuarios/reenviar-verificacion/<int:id_usuario>', methods=['POST'])
def reenviar_verificacion(id_usuario):
    if session.get('rol_id') != 1:
        flash('Acceso denegado.', 'error')
        return redirect(url_for('main.index'))

    usuario = repositories.obtener_usuario_por_id(id_usuario)
    if not usuario:
        flash('Usuario no encontrado.', 'error')
    else:
        nombre, email, verificado = usuario
        if verificado:
            flash('Este usuario ya tiene su correo verificado.', 'success')
        else:
            try:
                enviar_correo_verificacion(email, nombre)
                flash(f'¡Enlace de verificación reenviado a {email}!', 'success')
            except Exception as e:
                flash(f'No se pudo reenviar el correo ({e}). Revisa tu configuración SMTP.', 'error')

    return redirect(url_for('main.registro_usuario'))


@main.route('/agregar_maestro/<tipo>', methods=['POST'])
def agregar_maestro(tipo):
    if session.get('rol_id') != 1:
        flash('Acceso denegado. Solo el Administrador puede modificar catálogos.', 'error')
        return redirect(url_for('main.productos'))
    nombre = request.form['nombre'].strip()
    descripcion = request.form.get('descripcion', '').strip()
    try:
        repositories.crear_maestro(tipo, nombre, descripcion)
        flash(f'¡{tipo.capitalize()} "{nombre}" agregada correctamente!', 'success')
    except psycopg2.errors.UniqueViolation:
        flash(f'Esa {tipo} ya existe en la base de datos.', 'error')
    except Exception as error:
        flash(f'Error al guardar: {error}', 'error')
    return redirect(url_for('main.productos'))


@main.route('/productos', methods=['GET', 'POST'])
def productos():
    if 'usuario_id' not in session:
        return redirect(url_for('main.login'))

    if request.method == 'POST':
        if session.get('rol_id') != 1:
            flash('Solo el Administrador puede registrar nuevos productos.', 'error')
            return redirect(url_for('main.productos'))

        fields = ('sku', 'nombre', 'escala', 'material', 'precio_costo_base', 'precio_venta_base', 'id_franquicia', 'id_fabricante', 'id_categoria', 'stock_minimo_alerta')
        values = [request.form[field].strip() for field in fields]
        values[2] = values[2] or 'No aplica'

        archivo_imagen = request.files.get('imagen')
        imagen_url = None

        if archivo_imagen and archivo_imagen.filename != '':
            if archivo_permitido(archivo_imagen.filename):
                ext = archivo_imagen.filename.rsplit('.', 1)[1].lower()
                nombre_seguro = secure_filename(f"{values[0]}.{ext}")
                
                carpeta_subidas = os.path.join(current_app.static_folder, 'uploads', 'productos')
                os.makedirs(carpeta_subidas, exist_ok=True)
                
                archivo_imagen.save(os.path.join(carpeta_subidas, nombre_seguro))
                imagen_url = f"uploads/productos/{nombre_seguro}"
            else:
                flash('Formato de imagen no válido. Usa PNG, JPG, JPEG o WEBP.', 'error')
                data = repositories.obtener_datos_productos()
                return render_template('productos.html', form_data=request.form, **data)

        values.append(imagen_url)

        try:
            repositories.crear_producto(*values)
            flash(f'¡Figura "{values[1]}" registrada con éxito!', 'success')
            return redirect(url_for('main.productos'))
        except psycopg2.errors.UniqueViolation:
            flash('El código SKU ya está asignado a otra figura.', 'error')
        except Exception as error:
            flash(f'Error al registrar figura: {error}', 'error')

        # Si hubo error en el POST, devuelve la vista conservando los datos
        data = repositories.obtener_datos_productos()
        return render_template('productos.html', form_data=request.form, **data)

    # Respuesta obligatoria para peticiones GET (cuando entras a la página)
    data = repositories.obtener_datos_productos()
    return render_template('productos.html', form_data={}, **data)

@main.route('/productos/editar/<int:id_producto>', methods=['POST'])
def editar_producto(id_producto):
    if session.get('rol_id') != 1:
        flash('Acceso denegado. Solo el Administrador puede editar el catálogo.', 'error')
        return redirect(url_for('main.productos'))

    fields = ('sku', 'nombre', 'escala', 'material', 'precio_costo_base', 'precio_venta_base', 'id_franquicia', 'id_fabricante', 'id_categoria', 'stock_minimo_alerta')
    values = [request.form[field].strip() for field in fields]
    values[2] = values[2] or 'No aplica'

    archivo_imagen = request.files.get('imagen')
    imagen_url = None

    if archivo_imagen and archivo_imagen.filename != '':
        if archivo_permitido(archivo_imagen.filename):
            ext = archivo_imagen.filename.rsplit('.', 1)[1].lower()
            nombre_seguro = secure_filename(f"{values[0]}.{ext}")
            carpeta_subidas = os.path.join(current_app.static_folder, 'uploads', 'productos')
            os.makedirs(carpeta_subidas, exist_ok=True)
            archivo_imagen.save(os.path.join(carpeta_subidas, nombre_seguro))
            imagen_url = f"uploads/productos/{nombre_seguro}"
        else:
            flash('Formato de imagen no válido. Usa PNG, JPG, JPEG o WEBP.', 'error')
            return redirect(url_for('main.productos'))

    try:
        repositories.actualizar_producto(id_producto, *values, imagen_url)
        flash(f'¡Figura "{values[1]}" actualizada correctamente!', 'success')
    except psycopg2.errors.UniqueViolation:
        flash('Ese código SKU ya pertenece a otra figura registrada.', 'error')
    except Exception as error:
        flash(f'Error al actualizar figura: {error}', 'error')

    return redirect(url_for('main.productos'))


@main.route('/productos/eliminar/<int:id_producto>', methods=['POST'])
def eliminar_producto(id_producto):
    if session.get('rol_id') != 1:
        flash('Acceso denegado. Solo el Administrador puede eliminar figuras.', 'error')
        return redirect(url_for('main.productos'))

    try:
        img_url = repositories.eliminar_producto(id_producto)
        # Si tenía fotografía física guardada en static/uploads, también la limpiamos del disco
        if img_url:
            ruta_fisica = os.path.join(current_app.static_folder, img_url)
            if os.path.exists(ruta_fisica):
                os.remove(ruta_fisica)
        flash('Figura eliminada permanentemente del catálogo maestro.', 'success')
    except psycopg2.errors.ForeignKeyViolation:
        flash('No se puede eliminar esta figura porque ya está asignada en el Control de Stock o tiene historial de movimientos.', 'error')
    except Exception as error:
        flash(f'Error al intentar eliminar: {error}', 'error')

    return redirect(url_for('main.productos'))


@main.route('/inventario', methods=['GET'])
def inventario():
    if 'usuario_id' not in session:
        return redirect(url_for('main.login'))
    return render_template('inventario.html', **repositories.obtener_datos_inventario())


@main.route('/inventario/asignar', methods=['POST'])
def asignar_ubicacion():
    if session.get('rol_id') != 1:
        flash('Solo el Administrador puede asignar nuevas ubicaciones físicas.', 'error')
        return redirect(url_for('main.inventario'))
    try:
        repositories.asignar_ubicacion(
            request.form['id_producto'], request.form['id_estado'],
            request.form['ubicacion_almacen'].strip(),
        )
        flash('Ubicación física creada. Ya puedes registrar entradas de stock.', 'success')
    except psycopg2.errors.UniqueViolation:
        flash('Esa figura con ese mismo estado ya está registrada en esa ubicación.', 'error')
    except Exception as error:
        flash(f'Error al asignar ubicación: {error}', 'error')
    return redirect(url_for('main.inventario'))


@main.route('/inventario/movimiento', methods=['POST'])
def registrar_movimiento():
    if 'usuario_id' not in session:
        return redirect(url_for('main.login'))

    id_inventario = request.form['id_inventario']
    tipo_movimiento = request.form['tipo_movimiento']
    cantidad = int(request.form['cantidad'])
    id_proveedor = request.form.get('id_proveedor') or None
    motivo_base = request.form.get('motivo_nota', 'Movimiento').strip()
    id_usuario = session['usuario_id']

    try:
        repositories.registrar_movimiento(id_inventario, id_proveedor, id_usuario, tipo_movimiento, cantidad, motivo_base)
        flash(f'Movimiento registrado ({motivo_base}) y stock actualizado.', 'success')
    except psycopg2.Error as e:
        mensaje_bd = e.diag.message_primary if e.diag and e.diag.message_primary else str(e)
        flash(f'Operación rechazada: {mensaje_bd}', 'error')
    except Exception as e:
        flash(f'Error al registrar movimiento: {e}', 'error')

    return redirect(url_for('main.inventario'))



@main.route('/proveedores', methods=['GET', 'POST'])
def proveedores():
    if 'usuario_id' not in session:
        return redirect(url_for('main.login'))
    if request.method == 'POST':
        if session.get('rol_id') != 1:
            flash('Solo el Administrador puede registrar nuevos proveedores.', 'error')
            return redirect(url_for('main.proveedores'))
        datos = (
            request.form['nombre_empresa'].strip(), request.form.get('contacto_nombre', '').strip(),
            request.form.get('telefono', '').strip(), request.form.get('email', '').strip(),
        )
        try:
            repositories.crear_proveedor(datos)
            flash(f'¡Proveedor "{datos[0]}" registrado exitosamente!', 'success')
            return redirect(url_for('main.proveedores'))
        except psycopg2.errors.UniqueViolation:
            flash('Ya existe un proveedor registrado con ese nombre de empresa.', 'error')
        except Exception as error:
            flash(f'Error al registrar proveedor: {error}', 'error')
    return render_template('proveedores.html', proveedores=repositories.listar_proveedores())


@main.route('/inventario/nueva_ubicacion', methods=['POST'])
def nueva_ubicacion():
    if session.get('rol_id') != 1:
        flash('Acceso denegado. Solo el Administrador puede crear ubicaciones.', 'error')
        return redirect(url_for('main.inventario'))
    nombre = request.form['nombre'].strip()
    try:
        repositories.crear_ubicacion(nombre)
        flash(f'¡Ubicación "{nombre}" añadida a la lista!', 'success')
    except psycopg2.errors.UniqueViolation:
        flash('Esa ubicación física ya existe en el catálogo.', 'error')
    except Exception as error:
        flash(f'Error al guardar ubicación: {error}', 'error')
    return redirect(url_for('main.inventario'))


@main.route('/inventario/ocultar/<int:id_inventario>', methods=['POST'])
def ocultar_existencia(id_inventario):
    if session.get('rol_id') != 1:
        flash('Acceso denegado. Solo el Administrador puede archivar productos.', 'error')
        return redirect(url_for('main.inventario'))
    try:
        result = repositories.archivar_existencia(id_inventario)
        messages = {
            'no_existe': ('El registro seleccionado no existe.', 'error'),
            'con_stock': ('Solo puedes archivar ubicaciones cuyo stock haya llegado a 0.', 'error'),
            'archivado': ('Ubicación archivada. Ya no aparecerá en el stock ni generará alertas.', 'success'),
        }
        message, category = messages[result]
        flash(message, category)
    except Exception as error:
        flash(f'Error al archivar: {error}', 'error')
    return redirect(url_for('main.inventario'))
