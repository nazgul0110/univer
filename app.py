from flask import Flask, render_template, request, redirect, session
import sqlite3

app = Flask(__name__)
app.secret_key = "secret_key"

# ---------- DB ----------
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # USERS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT,
        course_year INTEGER
    )
    """)

    # SUBJECTS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        teacher_id INTEGER
    )
    """)

    # ASSIGNMENTS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        teacher_id INTEGER
    )
    """)

    # ENROLLMENTS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS enrollments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        subject_id INTEGER
    )
    """)

    # GRADES
    cur.execute("""
    CREATE TABLE IF NOT EXISTS grades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        subject_id INTEGER,
        grade TEXT
    )
    """)

    # ADMIN
    cur.execute("SELECT * FROM users WHERE role='admin'")
    if not cur.fetchone():
        cur.execute("""
        INSERT INTO users (name,email,password,role,course_year)
        VALUES (?,?,?,?,?)
        """, ("Admin", "admin@mail.com", "admin", "admin", 0))

    conn.commit()
    conn.close()


init_db()

# ---------- AUTH ----------
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        conn = get_db()
        cur = conn.cursor()

        cur.execute("SELECT * FROM users WHERE email=? AND password=?",
                    (request.form['email'], request.form['password']))

        user = cur.fetchone()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['role'] = user['role']

            if user['role'] == 'student':
                return redirect('/student')
            elif user['role'] == 'teacher':
                return redirect('/teacher')
            else:
                return redirect('/admin')

    return render_template("login.html")


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        conn = get_db()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO users (name,email,password,role,course_year)
        VALUES (?,?,?,?,?)
        """, (
            request.form['name'],
            request.form['email'],
            request.form['password'],
            'student',
            request.form['course_year']
        ))

        conn.commit()
        conn.close()
        return redirect('/')

    return render_template("register.html")


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ---------- STUDENT ----------
@app.route('/student')
def student():
    if session.get('role') != 'student':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT grade FROM grades WHERE student_id=?",
                (session['user_id'],))
    grades = cur.fetchall()

    nums = [float(g['grade']) for g in grades if g['grade'].isdigit()]
    avg = round(sum(nums)/len(nums), 2) if nums else 0

    return render_template("student_dashboard.html", grades=grades, avg=avg)

# ---------- TEACHER ----------
@app.route('/teacher')
def teacher():
    if session.get('role') != 'teacher':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT 
        u.id AS student_id,
        u.name AS student_name,
        s.id AS subject_id,
        s.name AS subject_name
    FROM enrollments e
    JOIN users u ON e.student_id = u.id
    JOIN subjects s ON e.subject_id = s.id
    WHERE s.teacher_id = ?
    """, (session['user_id'],))

    students = cur.fetchall()

    # орташа бал
    cur.execute("""
SELECT AVG(CAST(g.grade AS FLOAT))
FROM grades g
JOIN subjects s ON g.subject_id = s.id
WHERE s.teacher_id = ?
""", (session['user_id'],))
    avg = cur.fetchone()[0]
    avg = round(avg, 2) if avg else 0
    conn.close()

    return render_template("teacher_dashboard.html",
                       students=students,
                       avg=avg)

@app.route('/add_grade', methods=['POST'])
def add_grade():
    if session.get('role') != 'teacher':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    # оценка
    cur.execute("""
    INSERT INTO grades (student_id, subject_id, grade)
    VALUES (?,?,?)
    """, (
        request.form['student_id'],
        request.form['subject_id'],
        request.form['grade']
    ))

    conn.commit()

    
    cur.execute("""
    SELECT AVG(CAST(grade AS FLOAT))
    FROM grades g
    JOIN subjects s ON g.subject_id = s.id
    WHERE s.teacher_id = ?
    """, (session['user_id'],))

    avg = cur.fetchone()[0]
    avg = round(avg, 2) if avg else 0

    conn.close()

    
    session['avg'] = avg

    return redirect('/teacher')

@app.route('/add_subject', methods=['POST'])
def add_subject():
    if session.get('role') != 'admin':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO subjects (name, teacher_id)
    VALUES (?,?)
    """, (
        request.form['name'],
        request.form['teacher_id']
    ))

    conn.commit()
    conn.close()
    return redirect('/admin')

@app.route('/enroll_student', methods=['POST'])
def enroll_student():
    if session.get('role') != 'admin':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO enrollments (student_id, subject_id)
    VALUES (?,?)
    """, (
        request.form['student_id'],
        request.form['subject_id']
    ))

    conn.commit()
    conn.close()
    return redirect('/admin')
# ---------- ADMIN ----------
@app.route('/admin')
def admin():
    if session.get('role') != 'admin':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM users")
    users = cur.fetchall()

    cur.execute("SELECT * FROM users WHERE role='student'")
    students = cur.fetchall()

    cur.execute("SELECT * FROM users WHERE role='teacher'")
    teachers = cur.fetchall()

    cur.execute("SELECT * FROM subjects")
    subjects = cur.fetchall()

    conn.close()

    return render_template("admin_dashboard.html",
                           users=users,
                           students=students,
                           teachers=teachers,subjects=subjects)

@app.route('/add_teacher', methods=['POST'])
def add_teacher():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO users (name,email,password,role,course_year)
    VALUES (?,?,?,?,0)
    """, (
        request.form['name'],
        request.form['email'],
        request.form['password'],
        'teacher'
    ))

    conn.commit()
    conn.close()
    return redirect('/admin')


@app.route('/assign_student_teacher', methods=['POST'])
def assign_student_teacher():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO assignments (student_id, teacher_id)
    VALUES (?,?)
    """, (
        request.form['student_id'],
        request.form['teacher_id']
    ))

    conn.commit()
    conn.close()
    return redirect('/admin')


@app.route('/update_password', methods=['POST'])
def update_password():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("UPDATE users SET password=? WHERE id=?",
                (request.form['new_password'], request.form['user_id']))

    conn.commit()
    conn.close()
    return redirect('/admin')

@app.route('/delete_user/<int:user_id>')
def delete_user(user_id):
    if session.get('role') != 'admin':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    # нельзя удалить админа
    cur.execute("SELECT role FROM users WHERE id=?", (user_id,))
    user = cur.fetchone()

    if user and user['role'] == 'admin':
        conn.close()
        return redirect('/admin')

    # удаление
    cur.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()

    return redirect('/admin')
@app.route('/admin/students')
def admin_students():
    if session.get('role') != 'admin':
        return redirect('/')

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE role='student'")
    students = cur.fetchall()

    conn.close()

    return render_template("admin_students.html", students=students)

if __name__ == "__main__":
    app.run(debug=True)