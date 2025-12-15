from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from datetime import datetime
from functools import wraps
from flask import abort



app = Flask(__name__)
app.secret_key = "secret123"  # нужен для сессий

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        con = sqlite3.connect("database.db")
        cur = con.cursor()
        cur.execute("SELECT role FROM users WHERE id=?", (session["user_id"],))
        role = cur.fetchone()
        con.close()
        if not role or role[0] != "admin":
            abort(403)  # запрещено
        return f(*args, **kwargs)
    return decorated_function


# ================== АДМИНКА ==================

@app.route("/admin")
@admin_required
def admin_panel():
    con = sqlite3.connect("database.db")
    cur = con.cursor()
    cur.execute("SELECT * FROM products")
    products = cur.fetchall()
    con.close()
    return render_template("admin.html", products=products)


@app.route("/admin/add", methods=["GET", "POST"])
@admin_required
def admin_add():
    if request.method == "POST":
        name = request.form["name"]
        type_ = request.form["type"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        description = request.form["description"]

        con = sqlite3.connect("database.db")
        cur = con.cursor()
        cur.execute("""
            INSERT INTO products (name, type, price, stock, description)
            VALUES (?, ?, ?, ?, ?)
        """, (name, type_, price, stock, description))
        con.commit()
        con.close()
        return redirect(url_for("admin_panel"))

    return render_template("admin_add.html")


@app.route("/admin/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def admin_edit(product_id):
    con = sqlite3.connect("database.db")
    cur = con.cursor()

    if request.method == "POST":
        name = request.form["name"]
        type_ = request.form["type"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        description = request.form["description"]

        cur.execute("""
            UPDATE products
            SET name=?, type=?, price=?, stock=?, description=?
            WHERE id=?
        """, (name, type_, price, stock, description, product_id))
        con.commit()
        con.close()
        return redirect(url_for("admin_panel"))

    cur.execute("SELECT * FROM products WHERE id=?", (product_id,))
    product = cur.fetchone()
    con.close()
    return render_template("admin_edit.html", product=product)


@app.route("/admin/delete/<int:product_id>")
@admin_required
def admin_delete(product_id):
    con = sqlite3.connect("database.db")
    cur = con.cursor()
    cur.execute("DELETE FROM products WHERE id=?", (product_id,))
    con.commit()
    con.close()
    return redirect(url_for("admin_panel"))



# ================== БАЗА ДАННЫХ ==================
def init_db():
    con = sqlite3.connect("database.db")
    cur = con.cursor()

    # ================= ТАБЛИЦА ПОЛЬЗОВАТЕЛЕЙ =================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'user'
        )
    """)

    # Добавляем администратора (только один раз)
    cur.execute("""
        INSERT OR IGNORE INTO users (username, password, role)
        VALUES (?, ?, ?)
    """, ("admin", "admin123", "admin"))

    # ================= ТАБЛИЦА ТОВАРОВ =================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            type TEXT,
            price REAL,
            stock INTEGER,
            description TEXT
        )
    """)

    # ================= ТАБЛИЦА КОРЗИНЫ =================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_id INTEGER,
            quantity INTEGER
        )
    """)

    # ================= ТАБЛИЦА ЗАКАЗОВ =================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            total REAL,
            created_at TEXT
        )
    """)

    # ================= ТАБЛИЦА ПОЗИЦИЙ ЗАКАЗОВ =================
    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            product_name TEXT,
            price REAL,
            quantity INTEGER
        )
    """)

    con.commit()
    con.close()



def add_sample_products():
    con = sqlite3.connect("database.db")
    cur = con.cursor()
    sample_data = [
        ("Баня Бочка Мини", "бочка", 50000, 5, "Компактная баня для дачи"),
        ("Баня Квадрат 4x4", "квадрат", 75000, 5, "Классическая квадратная баня"),
        ("Баня с террасой", "с террасой", 90000, 5, "Баня с просторной террасой"),
        ("Отечественная баня", "отечественные", 60000, 5, "Производство РФ"),
        ("Зарубежная баня", "зарубежные", 120000, 5, "Импортная баня высокого качества")
    ]
    cur.executemany("""
        INSERT INTO products (name, type, price, stock, description)
        VALUES (?, ?, ?, ?, ?)
    """, sample_data)
    con.commit()
    con.close()


init_db()
#add_sample_products()  # ❗ включать ТОЛЬКО один раз, если база пустая

# ================== ГЛАВНАЯ СТРАНИЦА ==================

@app.route("/")
def home():
    type_filter = request.args.get("type", "")
    search = request.args.get("search", "")
    sort_by = request.args.get("sort_by", "")
    sort_order = request.args.get("sort_order", "asc")
    price_min = request.args.get("price_min", "")
    price_max = request.args.get("price_max", "")

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if type_filter:
        query += " AND type=?"
        params.append(type_filter)

    if search:
        query += " AND LOWER(name) LIKE LOWER(?)"
        params.append(f"%{search}%")

    if price_min:
        query += " AND price >= ?"
        params.append(price_min)

    if price_max:
        query += " AND price <= ?"
        params.append(price_max)

    if sort_by in ["price", "name"]:
        if sort_order.lower() not in ["asc", "desc"]:
            sort_order = "asc"
        query += f" ORDER BY {sort_by} {sort_order.upper()}"

    con = sqlite3.connect("database.db")
    cur = con.cursor()
    cur.execute(query, params)
    products = cur.fetchall()
    con.close()

    return render_template("index.html", products=products)



# ================== РЕГИСТРАЦИЯ ==================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        con = sqlite3.connect("database.db")
        cur = con.cursor()
        try:
            cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            con.commit()
            con.close()
            return redirect(url_for("login"))
        except:
            con.close()
            return "Пользователь уже существует"

    return render_template("register.html")

# ================== ВХОД ==================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        con = sqlite3.connect("database.db")
        cur = con.cursor()
        cur.execute("SELECT id FROM users WHERE username=? AND password=?", (username, password))
        user = cur.fetchone()
        con.close()

        if user:
            session["user_id"] = user[0]
            session["username"] = username
            return redirect(url_for("home"))

        return "Неверный логин или пароль"

    return render_template("login.html")

# ================== ВЫХОД ==================

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

# ================== ДОБАВИТЬ В КОРЗИНУ ==================

@app.route("/add_to_cart/<int:product_id>")
def add_to_cart(product_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = sqlite3.connect("database.db")
    cur = con.cursor()

    cur.execute(
        "SELECT id FROM cart WHERE user_id=? AND product_id=?",
        (session["user_id"], product_id)
    )
    item = cur.fetchone()

    if item:
        cur.execute(
            "UPDATE cart SET quantity = quantity + 1 WHERE id=?",
            (item[0],)
        )
    else:
        cur.execute(
            "INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, 1)",
            (session["user_id"], product_id)
        )

    con.commit()
    con.close()

    return redirect(url_for("cart"))

# ================== КОРЗИНА ==================

@app.route("/cart")
def cart():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = sqlite3.connect("database.db")
    cur = con.cursor()
    cur.execute("""
    SELECT products.id, products.name, products.price, cart.quantity
    FROM cart
    JOIN products ON cart.product_id = products.id
    WHERE cart.user_id=?
""", (session["user_id"],))
    items = cur.fetchall()

    con.close()

    return render_template("cart.html", items=items)

#маршрут оформления заказа

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = sqlite3.connect("database.db")
    cur = con.cursor()

    # Получаем товары из корзины
    cur.execute("""
        SELECT products.id, products.name, products.price, cart.quantity
        FROM cart
        JOIN products ON cart.product_id = products.id
        WHERE cart.user_id=?
    """, (session["user_id"],))
    items = cur.fetchall()

    if request.method == "POST":
        # Получаем данные из формы
        name = request.form["name"]
        phone = request.form["phone"]
        email = request.form["email"]
        address = request.form["address"]
        card_number = request.form["card_number"]
        card_name = request.form["card_name"]
        cvv = request.form["cvv"]
        expiry = request.form["expiry"]

        total = sum(item[2] * item[3] for item in items)

        # Создаём заказ
        cur.execute("""
            INSERT INTO orders (user_id, total, created_at)
            VALUES (?, ?, ?)
        """, (session["user_id"], total, datetime.now().strftime("%Y-%m-%d %H:%M")))

        order_id = cur.lastrowid

        # Сохраняем товары заказа и уменьшаем склад
        for product_id, product_name, price, quantity in items:
            cur.execute("""
                INSERT INTO order_items (order_id, product_name, price, quantity)
                VALUES (?, ?, ?, ?)
            """, (order_id, product_name, price, quantity))

            cur.execute("""
                UPDATE products SET stock = stock - ?
                WHERE id = ?
            """, (quantity, product_id))

        # Очищаем корзину
        cur.execute("DELETE FROM cart WHERE user_id=?", (session["user_id"],))

        con.commit()
        con.close()

        return render_template("success.html", name=name)

    con.close()
    # GET запрос — отображаем форму
    return render_template("checkout.html", items=items)

#обновить пароль
@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        old_password = request.form["old_password"]
        new_password = request.form["new_password"]

        con = sqlite3.connect("database.db")
        cur = con.cursor()
        cur.execute("SELECT password FROM users WHERE id=?", (session["user_id"],))
        current_password = cur.fetchone()[0]

        if old_password != current_password:
            con.close()
            return "Старый пароль неверный"

        cur.execute("UPDATE users SET password=? WHERE id=?", (new_password, session["user_id"]))
        con.commit()
        con.close()
        return "Пароль успешно изменён"

    # GET — показываем форму
    return render_template("change_password.html")


@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = sqlite3.connect("database.db")
    cur = con.cursor()

    cur.execute("""
        SELECT id, total, created_at
        FROM orders
        WHERE user_id=?
        ORDER BY id DESC
    """, (session["user_id"],))
    orders_raw = cur.fetchall()

    orders = []
    for order in orders_raw:
        cur.execute("""
            SELECT product_name, price, quantity
            FROM order_items
            WHERE order_id=?
        """, (order[0],))
        items = cur.fetchall()
        orders.append((order[0], order[1], order[2], items))

    con.close()

    return render_template(
        "profile.html",
        username=session["username"],
        orders=orders
    )

@app.route("/remove_from_cart/<int:product_id>")
def remove_from_cart(product_id):
    if "user_id" not in session:
        return redirect("/login")

    con = sqlite3.connect("database.db")
    cur = con.cursor()
    cur.execute("DELETE FROM cart WHERE user_id=? AND product_id=?", (session["user_id"], product_id))
    con.commit()
    con.close()
    return redirect("/cart")



# ================== ЗАПУСК ==================

if __name__ == "__main__":
    app.run(debug=True)
