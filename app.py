from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
import qrcode
import io
import base64
import datetime
import secrets
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

class AttendanceSystem:
    def __init__(self):
        self.db_name = "attendance_old.db"
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Таблица студентов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                token TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Таблица преподавателей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Таблица посещаемости
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id) REFERENCES students (id)
            )
        ''')
        
        conn.commit()
        
        # Добавление тестового преподавателя
        cursor.execute('SELECT COUNT(*) FROM teachers')
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                'INSERT INTO teachers (name, email, password) VALUES (?, ?, ?)',
                ("Преподаватель Иванов", "teacher@mail.ru", generate_password_hash("teacher123"))
            )
            conn.commit()
        
        # Добавление тестовых студентов
        cursor.execute('SELECT COUNT(*) FROM students')
        if cursor.fetchone()[0] == 0:
            students = [
                ("std001", "Иванов Иван", "ivanov@mail.ru", "student123"),
                ("std002", "Петрова Мария", "petrova@mail.ru", "student123"),
                ("std003", "Сидоров Петр", "sidorov@mail.ru", "student123")
            ]
            for student_id, name, email, password in students:
                cursor.execute(
                    'INSERT INTO students (id, name, email, password, token) VALUES (?, ?, ?, ?, ?)',
                    (student_id, name, email, generate_password_hash(password), self.generate_token())
                )
            conn.commit()
        
        conn.close()
    
    def generate_token(self):
        """Генерация уникального токена"""
        return secrets.token_urlsafe(16)
    
    # Авторизация
    def login_student(self, email, password):
        """Вход студента"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, password FROM students WHERE email = ?', (email,))
        row = cursor.fetchone()
        conn.close()
        
        if row and check_password_hash(row[2], password):
            return {"success": True, "student_id": row[0], "name": row[1]}
        return {"success": False, "message": "Неверный email или пароль"}
    
    def login_teacher(self, email, password):
        """Вход преподавателя"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, password FROM teachers WHERE email = ?', (email,))
        row = cursor.fetchone()
        conn.close()
        
        if row and check_password_hash(row[2], password):
            return {"success": True, "teacher_id": row[0], "name": row[1]}
        return {"success": False, "message": "Неверный email или пароль"}
    
    def register_student(self, student_id, name, email, password):
        """Регистрация студента"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        try:
            token = self.generate_token()
            cursor.execute(
                'INSERT INTO students (id, name, email, password, token) VALUES (?, ?, ?, ?, ?)',
                (student_id, name, email, generate_password_hash(password), token)
            )
            conn.commit()
            conn.close()
            return {"success": True, "message": "Регистрация успешна"}
        except sqlite3.IntegrityError:
            conn.close()
            return {"success": False, "message": "Email или ID уже используется"}
    
    # Методы для студентов
    def get_student_info(self, student_id):
        """Получить информацию о студенте"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, email, token FROM students WHERE id = ?', (student_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {"id": row[0], "name": row[1], "email": row[2], "token": row[3]}
        return None
    
    def get_student_attendance(self, student_id):
        """Получить посещаемость студента"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT date, time FROM attendance 
            WHERE student_id = ? 
            ORDER BY created_at DESC
        ''', (student_id,))
        
        attendance = []
        for row in cursor.fetchall():
            attendance.append({"date": row[0], "time": row[1]})
        
        conn.close()
        return attendance
    
    # Методы для преподавателей
    def get_all_students(self):
        """Получить всех студентов"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, email, token FROM students ORDER BY id')
        students = {}
        for row in cursor.fetchall():
            students[row[0]] = {"name": row[1], "email": row[2], "token": row[3]}
        conn.close()
        return students
    
    def add_student(self, student_id, name, email, password):
        """Добавить нового студента (преподаватель)"""
        return self.register_student(student_id, name, email, password)
    
    def delete_student(self, student_id):
        """Удалить студента"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT name FROM students WHERE id = ?', (student_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return {"success": False, "message": "Студент не найден"}
        
        student_name = row[0]
        
        cursor.execute('DELETE FROM attendance WHERE student_id = ?', (student_id,))
        cursor.execute('DELETE FROM students WHERE id = ?', (student_id,))
        
        conn.commit()
        conn.close()
        return {"success": True, "message": f"Студент {student_name} удалён"}
    
    def get_all_attendance(self):
        """Получить всю посещаемость"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT s.id, s.name, a.date, a.time
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            ORDER BY a.created_at DESC
        ''')
        
        attendance_data = {}
        for row in cursor.fetchall():
            student_id, name, date, time = row
            if student_id not in attendance_data:
                attendance_data[student_id] = {
                    "name": name,
                    "attendance": []
                }
            attendance_data[student_id]["attendance"].append({
                "date": date,
                "time": time
            })
        
        conn.close()
        return attendance_data
    
    # QR-код
    def generate_qr_base64(self, student_id):
        """Генерация QR-кода в формате base64"""
        student = self.get_student_info(student_id)
        if not student:
            return None
        
        qr_data = f"ID:{student_id}|TOKEN:{student['token']}"
        
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return img_str
    
    def mark_attendance(self, student_id, token):
        """Отметка посещаемости с проверкой токена"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT name, token FROM students WHERE id = ?', (student_id,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return {"success": False, "message": "Студент не найден"}
        
        student_name, stored_token = row
        
        if stored_token != token:
            conn.close()
            return {"success": False, "message": "Неверный QR-код"}
        
        now = datetime.datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        
        cursor.execute(
            'INSERT INTO attendance (student_id, date, time) VALUES (?, ?, ?)',
            (student_id, date_str, time_str)
        )
        
        new_token = self.generate_token()
        cursor.execute('UPDATE students SET token = ? WHERE id = ?', (new_token, student_id))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "message": f"Посещаемость отмечена: {student_name}",
            "student": student_name,
            "time": f"{date_str} {time_str}"
        }

system = AttendanceSystem()

# HTML шаблоны
LOGIN_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Вход в систему</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 20px;
            padding: 40px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            max-width: 400px;
            width: 100%;
        }
        h1 { color: #333; margin-bottom: 30px; text-align: center; }
        .tabs {
            display: flex;
            margin-bottom: 30px;
            border-bottom: 2px solid #eee;
        }
        .tab {
            flex: 1;
            padding: 15px;
            text-align: center;
            cursor: pointer;
            color: #999;
            border-bottom: 3px solid transparent;
            transition: all 0.3s;
        }
        .tab.active {
            color: #667eea;
            border-bottom-color: #667eea;
        }
        .form-content {
            display: none;
        }
        .form-content.active {
            display: block;
        }
        .form-group {
            margin-bottom: 20px;
        }
        .form-group label {
            display: block;
            margin-bottom: 5px;
            color: #333;
            font-weight: bold;
        }
        .form-group input {
            width: 100%;
            padding: 12px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }
        .btn {
            width: 100%;
            padding: 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 16px;
            cursor: pointer;
            transition: background 0.3s;
        }
        .btn:hover {
            background: #5568d3;
        }
        .message {
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 20px;
            display: none;
            text-align: center;
        }
        .message.success { background: #d4edda; color: #155724; }
        .message.error { background: #f8d7da; color: #721c24; }
        .password-wrapper {
            position: relative;
        }
        .password-toggle {
            position: absolute;
            right: 10px;
            top: 50%;
            transform: translateY(-50%);
            cursor: pointer;
            color: #667eea;
            font-size: 14px;
            user-select: none;
        }
        .form-group input[type="password"],
        .form-group input[type="text"] {
            padding-right: 45px;
        }
        .link-text {
            text-align: center;
            margin-top: 15px;
            color: #667eea;
            cursor: pointer;
            font-size: 14px;
        }
        .link-text:hover {
            text-decoration: underline;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Система посещаемости</h1>
        
        <div class="tabs">
            <div class="tab active" onclick="switchTab('student')">Студент</div>
            <div class="tab" onclick="switchTab('teacher')">Преподаватель</div>
        </div>
        
        <div id="message" class="message"></div>
        
        <!-- Вход студента -->
        <div id="student-form" class="form-content active">
            <form onsubmit="login('student'); return false;">
                <div class="form-group">
                    <label>Email:</label>
                    <input type="email" id="student-email" required>
                </div>
                <div class="form-group">
                    <label>Пароль:</label>
                    <div class="password-wrapper">
                        <input type="password" id="student-password" required>
                        <span class="password-toggle" onclick="togglePassword('student-password')">👁️</span>
                    </div>
                </div>
                <button type="submit" class="btn">Войти</button>
            </form>
            <div class="link-text" onclick="showRegisterForm()">Нет аккаунта? Зарегистрироваться</div>
        </div>
        
        <!-- Регистрация студента -->
        <div id="register-form" class="form-content">
            <form onsubmit="register(); return false;">
                <div class="form-group">
                    <label>ID студента:</label>
                    <input type="text" id="register-id" placeholder="Например: std004" required>
                </div>
                <div class="form-group">
                    <label>ФИО:</label>
                    <input type="text" id="register-name" placeholder="Иванов Иван Иванович" required>
                </div>
                <div class="form-group">
                    <label>Email:</label>
                    <input type="email" id="register-email" placeholder="student@mail.ru" required>
                </div>
                <div class="form-group">
                    <label>Пароль:</label>
                    <div class="password-wrapper">
                        <input type="password" id="register-password" placeholder="Минимум 6 символов" required>
                        <span class="password-toggle" onclick="togglePassword('register-password')">👁️</span>
                    </div>
                </div>
                <div class="form-group">
                    <label>Подтвердите пароль:</label>
                    <div class="password-wrapper">
                        <input type="password" id="register-password-confirm" placeholder="Повторите пароль" required>
                        <span class="password-toggle" onclick="togglePassword('register-password-confirm')">👁️</span>
                    </div>
                </div>
                <button type="submit" class="btn">Зарегистрироваться</button>
            </form>
            <div class="link-text" onclick="showLoginForm()">Уже есть аккаунт? Войти</div>
        </div>
        
        <!-- Вход преподавателя -->
        <div id="teacher-form" class="form-content">
            <form onsubmit="login('teacher'); return false;">
                <div class="form-group">
                    <label>Email:</label>
                    <input type="email" id="teacher-email" required>
                </div>
                <div class="form-group">
                    <label>Пароль:</label>
                    <div class="password-wrapper">
                        <input type="password" id="teacher-password" required>
                        <span class="password-toggle" onclick="togglePassword('teacher-password')">👁️</span>
                    </div>
                </div>
                <button type="submit" class="btn">Войти</button>
            </form>
        </div>
    </div>
    
    <script>
        function togglePassword(inputId) {
            const input = document.getElementById(inputId);
            if (input.type === 'password') {
                input.type = 'text';
            } else {
                input.type = 'password';
            }
        }
        
        function switchTab(type) {
            const tabs = document.querySelectorAll('.tab');
            const forms = document.querySelectorAll('.form-content');
            
            tabs.forEach(tab => tab.classList.remove('active'));
            forms.forEach(form => form.classList.remove('active'));
            
            if (type === 'student') {
                tabs[0].classList.add('active');
                document.getElementById('student-form').classList.add('active');
            } else {
                tabs[1].classList.add('active');
                document.getElementById('teacher-form').classList.add('active');
            }
            
            document.getElementById('message').style.display = 'none';
        }
        
        function showRegisterForm() {
            document.getElementById('student-form').classList.remove('active');
            document.getElementById('register-form').classList.add('active');
            document.getElementById('message').style.display = 'none';
        }
        
        function showLoginForm() {
            document.getElementById('register-form').classList.remove('active');
            document.getElementById('student-form').classList.add('active');
            document.getElementById('message').style.display = 'none';
        }
        
        function register() {
            const studentId = document.getElementById('register-id').value.trim();
            const name = document.getElementById('register-name').value.trim();
            const email = document.getElementById('register-email').value.trim();
            const password = document.getElementById('register-password').value;
            const passwordConfirm = document.getElementById('register-password-confirm').value;
            
            if (!studentId || !name || !email || !password) {
                showMessage('Заполните все поля', false);
                return;
            }
            
            if (password.length < 6) {
                showMessage('Пароль должен быть минимум 6 символов', false);
                return;
            }
            
            if (password !== passwordConfirm) {
                showMessage('Пароли не совпадают', false);
                return;
            }
            
            fetch('/register', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    student_id: studentId,
                    name: name,
                    email: email,
                    password: password
                })
            })
            .then(response => response.json())
            .then(data => {
                showMessage(data.message, data.success);
                if (data.success) {
                    setTimeout(() => {
                        showLoginForm();
                        showMessage('Теперь можете войти с вашими данными', true);
                    }, 2000);
                }
            });
        }
        
        function login(type) {
            const email = document.getElementById(type + '-email').value;
            const password = document.getElementById(type + '-password').value;
            
            fetch('/login', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({type: type, email: email, password: password})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    window.location.href = data.redirect;
                } else {
                    showMessage(data.message, false);
                }
            });
        }
        
        function showMessage(text, isSuccess) {
            const messageDiv = document.getElementById('message');
            messageDiv.textContent = text;
            messageDiv.className = 'message ' + (isSuccess ? 'success' : 'error');
            messageDiv.style.display = 'block';
        }
    </script>
</body>
</html>
"""

STUDENT_DASHBOARD = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Личный кабинет студента</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
        }
        .header {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .header h1 {
            color: #333;
        }
        .logout-btn {
            padding: 10px 20px;
            background: #dc3545;
            color: white;
            text-decoration: none;
            border-radius: 5px;
        }
        .card {
            background: white;
            border-radius: 10px;
            padding: 30px;
            margin-bottom: 20px;
        }
        .qr-container {
            text-align: center;
            padding: 20px;
            background: #f5f5f5;
            border-radius: 10px;
        }
        .qr-code { max-width: 100%; height: auto; }
        h2 { color: #667eea; margin-bottom: 20px; }
        .attendance-list {
            list-style: none;
        }
        .attendance-item {
            padding: 10px;
            margin: 5px 0;
            background: #f8f9fa;
            border-radius: 5px;
            border-left: 4px solid #667eea;
        }
        .no-data {
            text-align: center;
            color: #999;
            padding: 20px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{{ student_name }}</h1>
            <a href="/logout" class="logout-btn">Выйти</a>
        </div>
        
        <div class="card">
            <h2>Ваш QR-код</h2>
            <div class="qr-container">
                <img src="data:image/png;base64,{{ qr_code }}" alt="QR Code" class="qr-code">
            </div>
            <p style="text-align: center; margin-top: 15px; color: #666;">
                Покажите этот код преподавателю для отметки посещаемости
            </p>
        </div>
        
        <div class="card">
            <h2>Моя посещаемость</h2>
            {% if attendance %}
                <p style="margin-bottom: 15px;">Всего посещений: {{ attendance|length }}</p>
                <ul class="attendance-list">
                    {% for record in attendance %}
                    <li class="attendance-item">
                        {{ record.date }} в {{ record.time }}
                    </li>
                    {% endfor %}
                </ul>
            {% else %}
                <div class="no-data">Пока нет записей о посещаемости</div>
            {% endif %}
        </div>
    </div>
</body>
</html>
"""

TEACHER_DASHBOARD = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Панель преподавателя</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
        }
        .header {
            background: white;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .header h1 { color: #333; }
        .logout-btn {
            padding: 10px 20px;
            background: #dc3545;
            color: white;
            text-decoration: none;
            border-radius: 5px;
        }
        .card {
            background: white;
            border-radius: 10px;
            padding: 30px;
            margin-bottom: 20px;
        }
        h2 { color: #667eea; margin-bottom: 20px; }
        .student-list { list-style: none; }
        .student-item {
            background: #f8f9fa;
            margin: 10px 0;
            padding: 15px;
            border-radius: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .btn {
            padding: 8px 15px;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            border: none;
            cursor: pointer;
            margin-left: 5px;
        }
        .btn-primary { background: #667eea; }
        .btn-danger { background: #dc3545; }
        .btn-success { background: #28a745; }
        .btn-warning { background: #ffc107; color: #333; }
        .btn-large {
            width: 100%;
            font-size: 16px;
            padding: 15px;
            margin-top: 10px;
        }
        .add-form {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            margin-top: 15px;
            display: none;
        }
        .add-form.active { display: block; }
        .form-group {
            margin-bottom: 15px;
        }
        .form-group label {
            display: block;
            margin-bottom: 5px;
            color: #333;
            font-weight: bold;
        }
        .form-group input {
            width: 100%;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }
        .message {
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
            display: none;
            text-align: center;
        }
        .message.success { background: #d4edda; color: #155724; }
        .message.error { background: #f8d7da; color: #721c24; }
        .student-buttons { display: flex; gap: 5px; }
        .password-wrapper {
            position: relative;
        }
        .password-toggle {
            position: absolute;
            right: 10px;
            top: 50%;
            transform: translateY(-50%);
            cursor: pointer;
            color: #667eea;
            font-size: 14px;
            user-select: none;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Панель преподавателя</h1>
            <a href="/logout" class="logout-btn">Выйти</a>
        </div>
        
        <div class="card">
            <h2>Список студентов</h2>
            <ul class="student-list">
                {% for id, student in students.items() %}
                <li class="student-item">
                    <div>
                        <strong>{{ student.name }}</strong><br>
                        <small>ID: {{ id }} | Email: {{ student.email }}</small>
                    </div>
                    <div class="student-buttons">
                        <button class="btn btn-danger" onclick="deleteStudent('{{ id }}', '{{ student.name }}')">Удалить</button>
                    </div>
                </li>
                {% endfor %}
            </ul>
            
            <button class="btn btn-success btn-large" onclick="toggleAddForm()">Добавить студента</button>
            
            <div class="add-form" id="addForm">
                <div class="form-group">
                    <label>ID студента:</label>
                    <input type="text" id="studentId" placeholder="Например: std004">
                </div>
                <div class="form-group">
                    <label>ФИО студента:</label>
                    <input type="text" id="studentName" placeholder="Например: Иванов Иван">
                </div>
                <div class="form-group">
                    <label>Email:</label>
                    <input type="email" id="studentEmail" placeholder="student@mail.ru">
                </div>
                <div class="form-group">
                    <label>Пароль:</label>
                    <div class="password-wrapper">
                        <input type="password" id="studentPassword" placeholder="Минимум 6 символов">
                        <span class="password-toggle" onclick="togglePasswordField('studentPassword')">👁️</span>
                    </div>
                </div>
                <button class="btn btn-success btn-large" onclick="addStudent()">Сохранить</button>
                <div class="message" id="message"></div>
            </div>
        </div>
        
        <div class="card">
            <a href="/teacher/scanner" class="btn btn-primary btn-large">Сканировать QR-коды</a>
            <a href="/teacher/attendance" class="btn btn-warning btn-large">Посмотреть посещаемость</a>
        </div>
    </div>
    
    <script>
        function togglePasswordField(inputId) {
            const input = document.getElementById(inputId);
            if (input.type === 'password') {
                input.type = 'text';
            } else {
                input.type = 'password';
            }
        }
        
        function toggleAddForm() {
            const form = document.getElementById('addForm');
            form.classList.toggle('active');
        }
        
        function addStudent() {
            const studentId = document.getElementById('studentId').value.trim();
            const studentName = document.getElementById('studentName').value.trim();
            const studentEmail = document.getElementById('studentEmail').value.trim();
            const studentPassword = document.getElementById('studentPassword').value.trim();
            
            if (!studentId || !studentName || !studentEmail || !studentPassword) {
                showMessage('Заполните все поля', false);
                return;
            }
            
            if (studentPassword.length < 6) {
                showMessage('Пароль должен быть минимум 6 символов', false);
                return;
            }
            
            fetch('/teacher/add_student', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    student_id: studentId,
                    student_name: studentName,
                    student_email: studentEmail,
                    student_password: studentPassword
                })
            })
            .then(response => response.json())
            .then(data => {
                showMessage(data.message, data.success);
                if (data.success) {
                    setTimeout(() => location.reload(), 1500);
                }
            });
        }
        
        function deleteStudent(studentId, studentName) {
            if (!confirm(`Удалить студента ${studentName}?`)) {
                return;
            }
            
            fetch('/teacher/delete_student', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({student_id: studentId})
            })
            .then(response => response.json())
            .then(data => {
                alert(data.message);
                if (data.success) {
                    location.reload();
                }
            });
        }
        
        function showMessage(text, isSuccess) {
            const messageDiv = document.getElementById('message');
            messageDiv.textContent = text;
            messageDiv.className = 'message ' + (isSuccess ? 'success' : 'error');
            messageDiv.style.display = 'block';
        }
    </script>
</body>
</html>
"""

SCANNER_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Сканер QR-кодов</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 600px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            padding: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        h1 { color: #333; margin-bottom: 20px; text-align: center; }
        #reader { border-radius: 10px; overflow: hidden; margin: 20px 0; }
        .result {
            padding: 15px;
            border-radius: 10px;
            margin-top: 20px;
            display: none;
            text-align: center;
        }
        .success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        .back-btn {
            display: inline-block;
            margin-top: 20px;
            padding: 10px 20px;
            background: #11998e;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            text-align: center;
        }
    </style>
    <script src="https://unpkg.com/html5-qrcode"></script>
</head>
<body>
    <div class="container">
        <h1>Сканирование QR-кода</h1>
        <div id="reader"></div>
        <div id="result" class="result"></div>
        <a href="/teacher/dashboard" class="back-btn">Назад</a>
    </div>
    <script>
        let isScanning = true;
        
        function onScanSuccess(decodedText) {
            if (!isScanning) return;
            isScanning = false;
            
            const parts = decodedText.split('|');
            const studentId = parts[0].split(':')[1];
            const token = parts[1].split(':')[1];
            
            fetch('/scan', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({student_id: studentId, token: token})
            })
            .then(response => response.json())
            .then(data => {
                const resultDiv = document.getElementById('result');
                resultDiv.style.display = 'block';
                
                if (data.success) {
                    resultDiv.className = 'result success';
                    resultDiv.innerHTML = `${data.message}<br>Время: ${data.time}`;
                } else {
                    resultDiv.className = 'result error';
                    resultDiv.innerHTML = `${data.message}`;
                }
                
                setTimeout(() => {
                    isScanning = true;
                    resultDiv.style.display = 'none';
                }, 3000);
            });
        }
        
        const html5QrCode = new Html5Qrcode("reader");
        html5QrCode.start(
            { facingMode: "environment" },
            { fps: 10, qrbox: 250 },
            onScanSuccess
        );
    </script>
</body>
</html>
"""

ATTENDANCE_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Посещаемость</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: Arial, sans-serif;
            background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            padding: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        h1 { color: #333; margin-bottom: 30px; text-align: center; }
        .student-section {
            margin-bottom: 30px;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }
        .student-header {
            color: #f5576c;
            font-size: 20px;
            margin-bottom: 10px;
        }
        .attendance-count {
            color: #666;
            margin-bottom: 15px;
        }
        .attendance-list {
            list-style: none;
        }
        .attendance-item {
            background: white;
            padding: 10px 15px;
            margin: 5px 0;
            border-radius: 5px;
            border-left: 4px solid #f5576c;
        }
        .back-btn {
            display: inline-block;
            padding: 10px 20px;
            background: #f5576c;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            text-align: center;
        }
        .no-data {
            text-align: center;
            color: #999;
            padding: 40px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Посещаемость студентов</h1>
        
        {% if attendance_data %}
            {% for student_id, data in attendance_data.items() %}
            <div class="student-section">
                <div class="student-header">{{ data.name }} (ID: {{ student_id }})</div>
                <div class="attendance-count">Всего посещений: {{ data.attendance|length }}</div>
                <ul class="attendance-list">
                    {% for record in data.attendance %}
                    <li class="attendance-item">
                        {{ record.date }} в {{ record.time }}
                    </li>
                    {% endfor %}
                </ul>
            </div>
            {% endfor %}
        {% else %}
            <div class="no-data">
                Пока нет записей о посещаемости
            </div>
        {% endif %}
        
        <a href="/teacher/dashboard" class="back-btn">Назад на главную</a>
    </div>
</body>
</html>
"""

# Роуты
@app.route('/')
def index():
    if 'user_type' in session:
        if session['user_type'] == 'student':
            return redirect(url_for('student_dashboard'))
        elif session['user_type'] == 'teacher':
            return redirect(url_for('teacher_dashboard'))
    return render_template_string(LOGIN_PAGE)

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    user_type = data.get('type')
    email = data.get('email')
    password = data.get('password')
    
    if user_type == 'student':
        result = system.login_student(email, password)
        if result['success']:
            session['user_type'] = 'student'
            session['student_id'] = result['student_id']
            session['name'] = result['name']
            return jsonify({"success": True, "redirect": "/student/dashboard"})
    elif user_type == 'teacher':
        result = system.login_teacher(email, password)
        if result['success']:
            session['user_type'] = 'teacher'
            session['teacher_id'] = result['teacher_id']
            session['name'] = result['name']
            return jsonify({"success": True, "redirect": "/teacher/dashboard"})
    
    return jsonify({"success": False, "message": result.get('message', 'Ошибка входа')})

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    student_id = data.get('student_id')
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    
    if not all([student_id, name, email, password]):
        return jsonify({"success": False, "message": "Заполните все поля"})
    
    if len(password) < 6:
        return jsonify({"success": False, "message": "Пароль должен быть минимум 6 символов"})
    
    result = system.register_student(student_id, name, email, password)
    return jsonify(result)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/student/dashboard')
def student_dashboard():
    if 'user_type' not in session or session['user_type'] != 'student':
        return redirect(url_for('index'))
    
    student_id = session['student_id']
    qr_code = system.generate_qr_base64(student_id)
    attendance = system.get_student_attendance(student_id)
    
    return render_template_string(
        STUDENT_DASHBOARD,
        student_name=session['name'],
        qr_code=qr_code,
        attendance=attendance
    )

@app.route('/teacher/dashboard')
def teacher_dashboard():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return redirect(url_for('index'))
    
    students = system.get_all_students()
    return render_template_string(TEACHER_DASHBOARD, students=students)

@app.route('/teacher/scanner')
def teacher_scanner():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return redirect(url_for('index'))
    
    return render_template_string(SCANNER_PAGE)

@app.route('/teacher/attendance')
def teacher_attendance():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return redirect(url_for('index'))
    
    attendance_data = system.get_all_attendance()
    return render_template_string(ATTENDANCE_PAGE, attendance_data=attendance_data)

@app.route('/teacher/add_student', methods=['POST'])
def teacher_add_student():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return jsonify({"success": False, "message": "Доступ запрещён"})
    
    data = request.json
    student_id = data.get('student_id')
    student_name = data.get('student_name')
    student_email = data.get('student_email')
    student_password = data.get('student_password')
    
    if not all([student_id, student_name, student_email, student_password]):
        return jsonify({"success": False, "message": "Заполните все поля"})
    
    result = system.add_student(student_id, student_name, student_email, student_password)
    return jsonify(result)

@app.route('/teacher/delete_student', methods=['POST'])
def teacher_delete_student():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return jsonify({"success": False, "message": "Доступ запрещён"})
    
    data = request.json
    student_id = data.get('student_id')
    
    result = system.delete_student(student_id)
    return jsonify(result)

@app.route('/scan', methods=['POST'])
def scan():
    if 'user_type' not in session or session['user_type'] != 'teacher':
        return jsonify({"success": False, "message": "Доступ запрещён"})
    
    data = request.json
    student_id = data.get('student_id')
    token = data.get('token')
    
    result = system.mark_attendance(student_id, token)
    return jsonify(result)

if __name__ == '__main__':
    print("\n" + "="*50)
    print("СИСТЕМА ПОСЕЩАЕМОСТИ ЗАПУЩЕНА")
    print("="*50)
    print("\nОткройте в браузере:")
    print("   http://localhost:5000")
    print("\nТестовые данные:")
    print("   Студент: ivanov@mail.ru / student123")
    print("   Преподаватель: teacher@mail.ru / teacher123")
    print("\nБаза данных: attendance_old.db")
    print("="*50 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)