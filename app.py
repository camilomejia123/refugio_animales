from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mysqldb import MySQL
from datetime import date
from werkzeug.utils import secure_filename
from MySQLdb.cursors import DictCursor
import MySQLdb.cursors
import os


# Configuración de imágenes
UPLOAD_FOLDER = 'static/images'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

app = Flask(__name__)
app.secret_key = 'miclave123'

# Configuración de base de datos
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'refugio_animales'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
mysql = MySQL(app)

# Ruta principal - mostrar animales disponibles
@app.route('/')
def index():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM animales WHERE estado = 'Disponible'")
    animales = cur.fetchall()

    cur.execute("SELECT * FROM animales WHERE estado = 'Disponible' ORDER BY RAND() LIMIT 4")
    animales_destacados = cur.fetchall()
    cur.close()

    return render_template(
        'index.html',
        animales=animales,
        animales_destacados=animales_destacados
    )


# Login para admin
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form["nombre_usuario"]
        contrasena = request.form["contrasena"]

        cursor = mysql.connection.cursor()
        cursor.execute(
            "SELECT id_usuario, nombre_usuario, contrasena, rol "
            "FROM usuarios WHERE nombre_usuario = %s",
            (usuario,)
        )
        user = cursor.fetchone()
        cursor.close()

        if user and check_password_hash(user["contrasena"], contrasena):
            session["id_usuario"] = user["id_usuario"]
            session["nombre_usuario"] = user["nombre_usuario"]
            session["rol"] = user["rol"]

            if user["rol"] == "Admin":
                return redirect(url_for("panel_admin"))  # ← cambio aquí
            else:
                return redirect(url_for("voluntario_home"))
        else:
            flash("Usuario o contraseña incorrectos", "danger")

    return render_template("login.html")



# Cerrar sesión
@app.route('/logout')
def logout():
    session.clear()
    flash('Has cerrado sesión.')
    return redirect(url_for('login'))


@app.route('/registrar', methods=['GET', 'POST'])
def registrar():
    if request.method == 'POST':
        nombre = request.form.get('nombre_usuario', '').strip()
        contrasena = request.form.get('contrasena', '')
        confirmar = request.form.get('confirmar_contrasena', '')
        rol = request.form.get('rol', 'Voluntario')  # por defecto voluntario

        if not nombre or not contrasena:
            flash('Debes llenar usuario y contraseña.', 'danger')
            return redirect(url_for('registrar'))

        if contrasena != confirmar:
            flash('Las contraseñas no coinciden.', 'danger')
            return redirect(url_for('registrar'))

        try:
            cur = mysql.connection.cursor()

            # Validar si ya existe
            cur.execute("SELECT * FROM usuarios WHERE nombre_usuario = %s", (nombre,))
            existe = cur.fetchone()
            if existe:
                flash('El usuario ya está registrado.', 'danger')
                cur.close()
                return redirect(url_for('registrar'))

            # Guardar hash
            hashed = generate_password_hash(contrasena)
            cur.execute("INSERT INTO usuarios (nombre_usuario, contrasena, rol) VALUES (%s, %s, %s)", 
                        (nombre, hashed, rol))
            mysql.connection.commit()
            cur.close()

            flash('Registro exitoso. Ya puedes iniciar sesión.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            flash('Error al registrar usuario.', 'danger')
            print("ERROR registrar:", e)
            return redirect(url_for('registrar'))

    return render_template('registrar.html')


@app.route("/donar", methods=["GET", "POST"])
def donar():
    if request.method == "POST":
        nombre = request.form["nombre"]
        correo = request.form["correo"]
        tipo = request.form["tipo"]

        monto = request.form["monto"] if tipo == "Dinero" else None
        descripcion = request.form["descripcion"] if tipo == "Especie" else None

        # 🔹 Usar el objeto mysql en lugar de get_db_connection()
        cur = mysql.connection.cursor()

        cur.execute("""
            INSERT INTO donaciones (nombre_donante, correo, monto, descripcion, tipo)
            VALUES (%s, %s, %s, %s, %s)
        """, (nombre, correo, monto, descripcion, tipo))

        mysql.connection.commit()
        cur.close()

        flash("¡Gracias por tu donación!", "success")
        return redirect(url_for("donar"))

    return render_template("donar.html")


# Formulario de solicitud de adopción
@app.route('/solicitar', methods=['GET', 'POST'])
def solicitar_adopcion():
    if 'id_usuario' not in session:
        flash('Debes iniciar sesión para solicitar adopción.')
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(DictCursor)

    if request.method == 'POST':
        animal_id = request.form['animal_id']
        mensaje = request.form['mensaje']

        cur.execute("""
            INSERT INTO solicitudes (animal_id, mensaje, estado, fecha_solicitud, id_usuario)
            VALUES (%s, %s, 'Pendiente', CURDATE(), %s)
        """, (animal_id, mensaje, session['id_usuario']))
        mysql.connection.commit()
        cur.close()

        flash('¡Solicitud enviada con éxito!')
        return redirect(url_for('index'))

    # Para mostrar los animales disponibles en el select
    cur.execute("SELECT id_animal, nombre FROM animales WHERE estado='Disponible'")
    animales = cur.fetchall()
    cur.close()
    return render_template('solicitar.html', animales=animales)


@app.route('/admin')
def panel_admin():
    if 'id_usuario' not in session or session['rol'] != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT
            s.id_solicitud,
            u.nombre_usuario AS nombre_completo,
            a.nombre AS animal,
            s.fecha_solicitud,
            s.estado
        FROM solicitudes s
        JOIN usuarios u ON s.id_usuario = u.id_usuario
        JOIN animales a ON s.animal_id = a.id_animal
    """)
    solicitudes = cur.fetchall()
    cur.close()

    return render_template('admin.html', solicitudes=solicitudes)

# Aprobar solicitud
@app.route('/aprobar/<int:id_solicitud>')
def aprobar(id_solicitud):
    if 'id_usuario' not in session or session.get('rol') != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE solicitudes SET estado = 'Aprobada' WHERE id_solicitud = %s", (id_solicitud,))
    mysql.connection.commit()
    cur.close()
    flash('Solicitud aprobada correctamente.')
    return redirect(url_for('panel_admin'))


@app.route('/rechazar/<int:id_solicitud>')
def rechazar(id_solicitud):
    if 'id_usuario' not in session or session.get('rol') != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE solicitudes SET estado = 'Rechazada' WHERE id_solicitud = %s", (id_solicitud,))
    mysql.connection.commit()
    cur.close()
    flash('Solicitud rechazada correctamente.')
    return redirect(url_for('panel_admin'))

@app.route('/animales')
def animales():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM animales")
    lista = cur.fetchall()
    cur.close()
    return render_template('animales.html', animales=lista)


# Agregar nuevo animal
@app.route('/agregar', methods=['GET', 'POST'])
def agregar_animal():
    # Cambiado: verifica id_usuario en vez de 'usuario'
    if 'id_usuario' not in session or session.get('rol') != 'Admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        nombre = request.form['nombre']
        especie = request.form['especie']
        raza = request.form['raza']
        edad = request.form['edad']
        sexo = request.form['sexo']
        tamaño = request.form['tamaño']
        descripcion = request.form['descripcion']

        foto = request.files['foto']
        if foto and allowed_file(foto.filename):
            filename = secure_filename(foto.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            foto.save(filepath)
        else:
            filename = None

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO animales (nombre, especie, raza, edad, sexo, tamaño, descripcion, foto, estado)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'Disponible')
        """, (nombre, especie, raza, edad, sexo, tamaño, descripcion, filename))
        mysql.connection.commit()
        cur.close()

        flash('Animal agregado correctamente.')
        return redirect(url_for('panel_admin'))

    return render_template('agregar_animal.html')

@app.route('/editar_animal/<int:id_animal>', methods=['GET', 'POST'])
def editar_animal(id_animal):
    if 'id_usuario' not in session or session.get('rol') != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    # Si solo quieres mostrar el formulario para editar
    if request.method == 'GET':
        cur.execute("SELECT * FROM animales WHERE id_animal=%s", (id_animal,))
        animal = cur.fetchone()
        cur.close()
        return render_template('editar_animal.html', animal=animal)

    # Si es POST, actualizar
    nombre = request.form['nombre']
    especie = request.form['especie']
    raza = request.form['raza']
    edad = request.form['edad']
    sexo = request.form['sexo']
    tamaño = request.form['tamaño']
    descripcion = request.form['descripcion']

    cur.execute("""
        UPDATE animales
        SET nombre=%s, especie=%s, raza=%s, edad=%s, sexo=%s, tamaño=%s, descripcion=%s
        WHERE id_animal=%s
    """, (nombre, especie, raza, edad, sexo, tamaño, descripcion, id_animal))
    mysql.connection.commit()
    cur.close()
    flash('Animal actualizado correctamente.')
    return redirect(url_for('animales'))

# Eliminar animal (opcional)
@app.route('/eliminar_animal/<int:id_animal>')
def eliminar_animal(id_animal):
    if 'usuario' not in session or session['rol'] != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM animales WHERE id_animal = %s", (id_animal,))
    mysql.connection.commit()
    cur.close()
    flash('Animal eliminado correctamente.')
    return redirect(url_for('panel_admin'))

# testimonios
@app.route('/testimonios', methods=['GET', 'POST'])
def testimonios():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    if request.method == 'POST':
        nombre = request.form['nombre']
        mensaje = request.form['mensaje']
        cur.execute(
            "INSERT INTO testimonios (nombre, mensaje, fecha) VALUES (%s, %s, NOW())",
            (nombre, mensaje)
        )
        mysql.connection.commit()
        flash('¡Gracias por compartir tu experiencia!')
        return redirect(url_for('testimonios'))

    cur.execute("SELECT nombre, mensaje, DATE_FORMAT(fecha, '%d/%m/%Y') as fecha FROM testimonios ORDER BY fecha DESC")
    testimonios = cur.fetchall()
    cur.close()
    return render_template('testimonios.html', testimonios=testimonios)
    

# Ejecutar app
if __name__ == '__main__':
    app.run(debug=True)
