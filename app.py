from flask import Flask, render_template, request, redirect, url_for, session, flash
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
    cur.close()
    return render_template('layout.html', animales=animales)

# Formulario de solicitud de adopción
@app.route('/solicitar', methods=['GET', 'POST'])
def solicitar_adopcion():
    cur = mysql.connection.cursor(DictCursor)  # usar DictCursor

    if request.method == 'POST':
        nombre = request.form['nombre']
        telefono = request.form['telefono']
        email = request.form['email']
        direccion = request.form['direccion']
        ciudad = request.form['ciudad']
        ocupacion = request.form['ocupacion']
        animal_id = request.form['animal_id']
        mensaje = request.form['mensaje']


        cur.execute("""
            INSERT INTO solicitudes (nombre, telefono, email, direccion, ciudad, ocupacion, animal_id, fecha_solicitud, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (nombre, telefono, email, direccion, ciudad, ocupacion, animal_id, date.today(), 'Pendiente'))


        mysql.connection.commit()
        cur.close()
        flash('¡Solicitud enviada con éxito!')
        return redirect(url_for('index'))

    cur.execute("SELECT id_animal, nombre FROM animales WHERE estado = 'Disponible'")
    animales = cur.fetchall()
    cur.close()
    return render_template('solicitar.html', animales=animales)

# Login para admin
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        nombre_usuario = request.form['nombre_usuario']
        contrasena = request.form['contrasena']

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM usuarios WHERE nombre_usuario=%s AND contrasena=%s", (nombre_usuario, contrasena))
        user = cursor.fetchone()
        cursor.close()

        if user:
            session['usuario'] = user['nombre_usuario']
            session['rol'] = user['rol']
            flash('Inicio de sesión exitoso', 'success')

            if user['rol'] == 'Admin':
                return redirect('/admin')
            else:
                return redirect('/solicitar_adopcion')
        else:
            flash('Usuario o contraseña incorrectos', 'danger')

    return render_template('login.html')


# Cerrar sesión
@app.route('/logout')
def logout():
    session.clear()
    flash('Has cerrado sesión.')
    return redirect(url_for('login'))

# Panel de admin
@app.route('/admin')
def panel_admin():
    if 'usuario' not in session or session['rol'] != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("""
    SELECT s.id_solicitud, s.nombre, a.nombre AS animal, s.fecha_solicitud, s.estado
        FROM solicitudes s
        JOIN animales a ON s.animal_id = a.id_animal
    """)

    solicitudes = cur.fetchall()
    cur.close()
    return render_template('admin.html', solicitudes=solicitudes)

# Aprobar solicitud
@app.route('/aprobar/<int:id>')
def aprobar(id):
    if 'usuario' not in session or session['rol'] != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE solicitudes SET estado = 'Aprobada' WHERE id = %s", (id,))
    mysql.connection.commit()
    cur.close()
    flash('Solicitud aprobada correctamente.')
    return redirect(url_for('panel_admin'))

# Rechazar solicitud
@app.route('/rechazar/<int:id>')
def rechazar(id):
    if 'usuario' not in session or session['rol'] != 'Admin':
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE solicitudes SET estado = 'Rechazada' WHERE id = %s", (id,))
    mysql.connection.commit()
    cur.close()
    flash('Solicitud rechazada correctamente.')
    return redirect(url_for('panel_admin'))

# Agregar nuevo animal
@app.route('/agregar', methods=['GET', 'POST'])
def agregar_animal():
    if 'usuario' not in session or session['rol'] != 'Admin':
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Disponible')
        """, (nombre, especie, raza, edad, sexo, tamaño, descripcion, filename))
        mysql.connection.commit()
        cur.close()
        flash('Animal agregado correctamente.')
        return redirect(url_for('panel_admin'))

    return render_template('agregar.html')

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
@app.route('/testimonios')
def testimonios():
    return render_template('index.html')


# Ejecutar app
if __name__ == '__main__':
    app.run(debug=True)
