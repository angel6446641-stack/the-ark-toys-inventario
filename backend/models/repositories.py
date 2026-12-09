"""Consultas y operaciones de persistencia, agrupadas por dominio."""

from .database import obtener_conexion


def _fetch_one(sql, params=()):
    connection = obtener_conexion()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()
    finally:
        connection.close()


def _fetch_all(sql, params=()):
    connection = obtener_conexion()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


def _execute(sql, params=()):
    connection = obtener_conexion()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# Usuarios
def buscar_usuario(username):
    return _fetch_one("""
        SELECT id_usuario, username, password_hash, nombre_completo, id_rol, email_verificado, activo
        FROM public.usuarios
        WHERE username = %s;
    """, (username,))


def listar_hashes_usuarios():
    return _fetch_all("SELECT password_hash FROM public.usuarios;")


def listar_roles():
    return _fetch_all("SELECT id_rol, nombre FROM public.roles ORDER BY id_rol ASC;")


def crear_usuario(username, email, password_hash, nombre_completo, id_rol):
    _execute(
        "INSERT INTO public.usuarios (username, email, password_hash, nombre_completo, id_rol) "
        "VALUES (%s, %s, %s, %s, %s);",
        (username, email, password_hash, nombre_completo, id_rol),
    )


# Dashboard
def obtener_datos_dashboard():
    connection = obtener_conexion()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM public.productos;")
            total_productos = cursor.fetchone()[0]
            cursor.execute("SELECT COALESCE(SUM(stock_actual), 0) FROM public.inventario;")
            total_unidades = cursor.fetchone()[0]
            cursor.execute("""
                SELECT p.sku, p.nombre, e.codigo, i.ubicacion_almacen, i.stock_actual, p.stock_minimo_alerta
                FROM public.inventario i
                JOIN public.productos p ON i.id_producto = p.id_producto
                JOIN public.estados_conservacion e ON i.id_estado = e.id_estado
                WHERE i.stock_actual <= p.stock_minimo_alerta AND i.activo = TRUE
                ORDER BY i.stock_actual ASC, p.nombre ASC;
            """)
            alertas_stock = cursor.fetchall()
        return total_productos, total_unidades, alertas_stock
    finally:
        connection.close()


# Catálogos y productos
def crear_maestro(tipo, nombre, descripcion=''):
    queries = {
        'franquicia': ("INSERT INTO public.franquicias (nombre) VALUES (%s);", (nombre,)),
        'fabricante': ("INSERT INTO public.fabricantes (nombre) VALUES (%s);", (nombre,)),
        'categoria': (
            "INSERT INTO public.categorias (nombre, descripcion) VALUES (%s, %s);",
            (nombre, descripcion),
        ),
    }
    if tipo not in queries:
        raise ValueError('Tipo de catálogo no válido.')
    _execute(*queries[tipo])


def crear_producto(sku, nombre, escala, material, costo, venta, id_franquicia, id_fabricante, id_categoria, stock_min, imagen_url=None):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("""
            INSERT INTO public.productos 
            (sku, nombre, escala, material, precio_costo_base, precio_venta_base, id_franquicia, id_fabricante, id_categoria, stock_minimo_alerta, imagen_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """, (sku, nombre, escala, material, costo, venta, id_franquicia, id_fabricante, id_categoria, stock_min, imagen_url))
        conexion.commit()
    except Exception as e:
        conexion.rollback()
        raise e
    finally:
        cursor.close()
        conexion.close()


def obtener_datos_productos():
    return {
        'franquicias': _fetch_all("SELECT id_franquicia, nombre FROM public.franquicias ORDER BY nombre ASC;"),
        'fabricantes': _fetch_all("SELECT id_fabricante, nombre FROM public.fabricantes ORDER BY nombre ASC;"),
        'categorias': _fetch_all("SELECT id_categoria, nombre FROM public.categorias ORDER BY nombre ASC;"),
        'productos': _fetch_all("""
            SELECT p.id_producto, p.sku, p.nombre, p.escala, p.material, p.precio_venta_base,
                   c.nombre AS categoria, fr.nombre AS franquicia, fa.nombre AS fabricante,
                   p.imagen_url, p.precio_costo_base, p.stock_minimo_alerta,
                   p.id_franquicia, p.id_fabricante, p.id_categoria
            FROM public.productos p
            LEFT JOIN public.categorias c ON p.id_categoria = c.id_categoria
            LEFT JOIN public.franquicias fr ON p.id_franquicia = fr.id_franquicia
            LEFT JOIN public.fabricantes fa ON p.id_fabricante = fa.id_fabricante
            ORDER BY p.id_producto DESC;
        """),
    }


# Inventario
def obtener_datos_inventario():
    return {
        'existencias': _fetch_all("""
            SELECT i.id_inventario, p.sku, p.nombre, e.codigo, e.nombre AS estado_nombre,
                   i.ubicacion_almacen, i.stock_actual, p.stock_minimo_alerta, p.precio_venta_base
            FROM public.inventario i
            JOIN public.productos p ON i.id_producto = p.id_producto
            JOIN public.estados_conservacion e ON i.id_estado = e.id_estado
            WHERE i.activo = TRUE ORDER BY i.stock_actual ASC, p.nombre ASC;
        """),
        'productos': _fetch_all("SELECT id_producto, sku, nombre FROM public.productos ORDER BY nombre ASC;"),
        'estados': _fetch_all("SELECT id_estado, codigo, nombre FROM public.estados_conservacion ORDER BY id_estado ASC;"),
        'proveedores': _fetch_all("SELECT id_proveedor, nombre_empresa FROM public.proveedores ORDER BY nombre_empresa ASC;"),
        'ubicaciones': _fetch_all("SELECT id_ubicacion, nombre FROM public.ubicaciones ORDER BY nombre ASC;"),
        'historial': _fetch_all("""
            SELECT m.fecha_movimiento, p.nombre, e.codigo, m.tipo_movimiento, m.cantidad, u.username, m.motivo_nota
            FROM public.movimientos_stock m
            JOIN public.inventario i ON m.id_inventario = i.id_inventario
            JOIN public.productos p ON i.id_producto = p.id_producto
            JOIN public.estados_conservacion e ON i.id_estado = e.id_estado
            JOIN public.usuarios u ON m.id_usuario = u.id_usuario
            ORDER BY m.fecha_movimiento DESC LIMIT 15;
        """),
    }


def asignar_ubicacion(id_producto, id_estado, ubicacion):
    _execute("""
        INSERT INTO public.inventario (id_producto, id_estado, ubicacion_almacen, stock_actual)
        VALUES (%s, %s, %s, 0);
    """, (id_producto, id_estado, ubicacion))


def registrar_movimiento(id_inventario, id_proveedor, id_usuario, tipo_movimiento, cantidad, motivo_base):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        # 1. Contar cuántos movimientos previos existen con ese mismo motivo para generar el correlativo
        cursor.execute(
            "SELECT COUNT(*) FROM public.movimientos_stock WHERE motivo_nota LIKE %s;",
            (f"{motivo_base} #%",)
        )
        conteo = cursor.fetchone()[0] + 1
        motivo_numerado = f"{motivo_base} #{conteo:03d}"  # Ej: "Venta #001", "Compra #002", "Retiro (Daño / Pieza faltante) #001"

        # 2. Insertar el movimiento con la nota numerada automáticamente
        cursor.execute("""
            INSERT INTO public.movimientos_stock 
            (id_inventario, id_proveedor, id_usuario, tipo_movimiento, cantidad, motivo_nota)
            VALUES (%s, %s, %s, %s, %s, %s);
        """, (id_inventario, id_proveedor, id_usuario, tipo_movimiento, cantidad, motivo_numerado))
        
        conexion.commit()
    except Exception as e:
        conexion.rollback()
        raise e
    finally:
        cursor.close()
        conexion.close()



def crear_ubicacion(nombre):
    _execute("INSERT INTO public.ubicaciones (nombre) VALUES (%s);", (nombre,))


def archivar_existencia(id_inventario):
    connection = obtener_conexion()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT stock_actual FROM public.inventario WHERE id_inventario = %s;", (id_inventario,))
            result = cursor.fetchone()
            if result is None:
                return 'no_existe'
            if result[0] > 0:
                return 'con_stock'
            cursor.execute("UPDATE public.inventario SET activo = FALSE WHERE id_inventario = %s;", (id_inventario,))
        connection.commit()
        return 'archivado'
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# Proveedores
def crear_proveedor(datos):
    _execute("""
        INSERT INTO public.proveedores (nombre_empresa, contacto_nombre, telefono, email)
        VALUES (%s, %s, %s, %s);
    """, datos)


def listar_proveedores():
    return _fetch_all("""
        SELECT id_proveedor, nombre_empresa, contacto_nombre, telefono, email
        FROM public.proveedores ORDER BY nombre_empresa ASC;
    """)

def actualizar_producto(id_producto, sku, nombre, escala, material, costo, venta, id_franquicia, id_fabricante, id_categoria, stock_min, imagen_url=None):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        if imagen_url:
            cursor.execute("""
                UPDATE public.productos 
                SET sku=%s, nombre=%s, escala=%s, material=%s, precio_costo_base=%s, precio_venta_base=%s,
                    id_franquicia=%s, id_fabricante=%s, id_categoria=%s, stock_minimo_alerta=%s, imagen_url=%s
                WHERE id_producto=%s;
            """, (sku, nombre, escala, material, costo, venta, id_franquicia, id_fabricante, id_categoria, stock_min, imagen_url, id_producto))
        else:
            cursor.execute("""
                UPDATE public.productos 
                SET sku=%s, nombre=%s, escala=%s, material=%s, precio_costo_base=%s, precio_venta_base=%s,
                    id_franquicia=%s, id_fabricante=%s, id_categoria=%s, stock_minimo_alerta=%s
                WHERE id_producto=%s;
            """, (sku, nombre, escala, material, costo, venta, id_franquicia, id_fabricante, id_categoria, stock_min, id_producto))
        conexion.commit()
    except Exception as e:
        conexion.rollback()
        raise e
    finally:
        cursor.close()
        conexion.close()

def eliminar_producto(id_producto):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT imagen_url FROM public.productos WHERE id_producto = %s;", (id_producto,))
        fila = cursor.fetchone()
        img_url = fila[0] if fila else None

        cursor.execute("DELETE FROM public.productos WHERE id_producto = %s;", (id_producto,))
        conexion.commit()
        return img_url
    except Exception as e:
        conexion.rollback()
        raise e
    finally:
        cursor.close()
        conexion.close()

def obtener_roles():
    return _fetch_all("SELECT id_rol, nombre FROM public.roles ORDER BY id_rol ASC;")

def obtener_usuarios():
    return _fetch_all("""
        SELECT u.id_usuario, u.nombre_completo, u.username, u.email, 
               u.celular, r.nombre AS rol, u.email_verificado, u.activo
        FROM public.usuarios u
        JOIN public.roles r ON u.id_rol = r.id_rol
        ORDER BY u.id_usuario ASC;
    """)

def crear_usuario(username, email, password_hash, nombre_completo, id_rol, celular):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("""
            INSERT INTO public.usuarios (username, email, password_hash, nombre_completo, id_rol, celular, email_verificado, activo)
            VALUES (%s, %s, %s, %s, %s, %s, FALSE, TRUE);
        """, (username, email, password_hash, nombre_completo, id_rol, celular))
        conexion.commit()
    except Exception as e:
        conexion.rollback()
        raise e
    finally:
        cursor.close()
        conexion.close()

def verificar_email_usuario(email):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("UPDATE public.usuarios SET email_verificado = TRUE WHERE email = %s;", (email,))
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()

def alternar_estado_usuario(id_usuario):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("UPDATE public.usuarios SET activo = NOT activo WHERE id_usuario = %s;", (id_usuario,))
        conexion.commit()
    finally:
        cursor.close()
        conexion.close()
def obtener_usuario_por_id(id_usuario):
    return _fetch_one("""
        SELECT nombre_completo, email, email_verificado 
        FROM public.usuarios 
        WHERE id_usuario = %s;
    """, (id_usuario,))
