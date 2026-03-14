from flask import Flask, render_template, request, redirect, session
import sqlite3
import os
import uuid
from flask import jsonify
 

app = Flask(__name__)
app.secret_key = "secretkey"

# =========================
# UPLOAD FOLDER
# =========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
print("UPLOAD FOLDER:", UPLOAD_FOLDER)

# =========================
# DATABASE CONNECTION
# =========================
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

# =========================
# CREATE TABLES
# =========================
# =========================
# CREATE TABLES
# =========================
def create_tables():
    conn = get_db_connection()

    conn.execute('''
        CREATE TABLE IF NOT EXISTS properties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            city TEXT,
            type TEXT,
            business TEXT,
            price REAL,
            description TEXT,
            owner TEXT,
            contact TEXT,
            image TEXT,
            features TEXT
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            email TEXT,
            mobile TEXT,
            password TEXT
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS saved_properties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            property_id INTEGER
        )
    ''')

    # ✅ ORDERS TABLE ADDED
    conn.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            property_id INTEGER,
            amount REAL,
            payment_status TEXT,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()

create_tables()

# =========================
# HOME PAGE
# =========================
@app.route("/")
def home():
    conn = get_db_connection()
    cities = conn.execute("SELECT DISTINCT city FROM properties").fetchall()
    conn.close()
    return render_template("index.html", cities=cities)

# =========================
# ADMIN LOGIN
# =========================
ADMIN_USER = "admin"
ADMIN_PASS = "1234"

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username == ADMIN_USER and password == ADMIN_PASS:
            session["admin"] = True
            return redirect("/admin-dashboard")

        return "Invalid Credentials ❌"

    return render_template("admin_login.html")

# =========================
# ADMIN DASHBOARD
# =========================
@app.route("/admin-dashboard")
def admin_dashboard():

    if not session.get("admin"):
        return redirect("/admin-login")

    return render_template("admin_dashboard.html")

# =========================
# ADD PROPERTY
# =========================
@app.route("/add-property", methods=["GET", "POST"])
def add_property():

    if not session.get("admin"):
        return redirect("/admin-login")

    conn = get_db_connection()

    if request.method == "POST":

        title = request.form.get("title")
        city = request.form.get("city")
        ptype = request.form.get("type")
        business = request.form.get("business")
        price = request.form.get("price")
        description = request.form.get("description")
        owner = request.form.get("owner")
        contact = request.form.get("contact")
        features = request.form.get("features")

        image_file = request.files.get("image")
        filename = None

        if image_file and image_file.filename:

            os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

            ext = os.path.splitext(image_file.filename)[1]
            filename = str(uuid.uuid4()) + ext

            image_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            image_file.save(image_path)

            print("Saved Image:", filename)
            print("Saved Path:", image_path)

        else:
            print("No Image Uploaded")

        conn.execute("""
            INSERT INTO properties
            (title, city, type, business, price, description, owner, contact, image, features)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            title,
            city,
            ptype,
            business,
            float(price),
            description,
            owner,
            contact,
            filename,
            features
        ))

        conn.commit()
        return redirect("/add-property")

    properties = conn.execute("SELECT * FROM properties").fetchall()
    conn.close()

    return render_template("add_property.html", properties=properties)

# =========================
# VIEW PROPERTIES
# =========================
@app.route("/properties")
def view_properties():

    conn = get_db_connection()
    properties = conn.execute("SELECT * FROM properties").fetchall()
    conn.close()

    return render_template("properties.html", properties=properties)

# =========================
# SEARCH
# =========================
@app.route("/search", methods=["POST"])
def search():

    ptype = request.form.get("type")
    city = request.form.get("city")

    conn = get_db_connection()

    query = "SELECT * FROM properties WHERE 1=1"
    params = []

    if ptype and ptype != "All":
        query += " AND type=?"
        params.append(ptype)

    if city and city != "All":
        query += " AND city=?"
        params.append(city)

    properties = conn.execute(query, params).fetchall()
    conn.close()

    return render_template("properties.html", properties=properties)

# =========================
# PROPERTY DETAILS + PREDICTION
# =========================
@app.route("/property/<int:id>", methods=["GET", "POST"])
def property_details(id):

    conn = get_db_connection()

    property = conn.execute(
        "SELECT * FROM properties WHERE id=?",
        (id,)
    ).fetchone()

    if property is None:
        conn.close()
        return "Property Not Found ❌"

    growth_rate = 0.08
    predicted_price = None
    years = None

    if request.method == "POST":
        years = int(request.form.get("years"))
        current_price = float(property["price"])
        predicted_price = int(current_price * (1 + growth_rate) ** years)

    conn.close()

    return render_template(
        "property_details.html",
        property=property,
        predicted_price=predicted_price,
        years=years
    )
#===============================
# DELETE PROPERTY
# =========================
@app.route("/delete-property/<int:id>")
def delete_property(id):

    if not session.get("admin"):
        return redirect("/admin-login")

    conn = get_db_connection()

    property = conn.execute(
        "SELECT image FROM properties WHERE id=?",
        (id,)
    ).fetchone()

    if property and property["image"]:
        image_path = os.path.join(app.config["UPLOAD_FOLDER"], property["image"])
        if os.path.exists(image_path):
            os.remove(image_path)

    conn.execute("DELETE FROM properties WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/add-property")

# =========================
# EDIT PROPERTY
# =========================
@app.route("/edit-property/<int:id>", methods=["GET", "POST"])
def edit_property(id):

    if not session.get("admin"):
        return redirect("/admin-login")

    conn = get_db_connection()

    if request.method == "POST":

        title = request.form.get("title")
        city = request.form.get("city")
        price = float(request.form.get("price"))
        business = request.form['business']
        type = request.form['type']
        description = request.form['description']
        owner = request.form['owner']
        contact = request.form['contact']
        features = request.form['features']
 

        image_file = request.files.get("image")
        filename = request.form.get("old_image")

        if image_file and image_file.filename:
            ext = os.path.splitext(image_file.filename)[1]
            filename = str(uuid.uuid4()) + ext

            image_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            image_file.save(image_path)

        conn.execute("""
            UPDATE properties
            SET title=?, city=?, price=?, image=?
            WHERE id=?
        """, (title, city, price, filename, id))

        conn.commit()
        conn.close()

        return redirect("/add-property")

    property = conn.execute(
        "SELECT * FROM properties WHERE id=?",
        (id,)
    ).fetchone()

    conn.close()
    return render_template("edit_property.html", property=property)

# =========================
# USER LOGIN
# =========================
@app.route('/login', methods=['GET', 'POST'])
def user_login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()

        user = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (username, password)
        ).fetchone()

        conn.close()

        if user:
            session["user"] = user["id"]
            return redirect('/')

        return render_template("login.html", error=True)

    return render_template('login.html')
# =========================
# REGISTER
# =========================
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form['username']
        email = request.form['email']
        mobile = request.form['mobile']
        password = request.form['password']
        confirm = request.form['confirm']

        if password != confirm:
            return "Password not matching ❌"

        conn = get_db_connection()

        conn.execute(
            "INSERT INTO users (username, email, mobile, password) VALUES (?, ?, ?, ?)",
            (username, email, mobile, password)
        )

        conn.commit()
        conn.close()

        return redirect('/login')

    return render_template('register.html')

# =========================
# ABOUT 
# =========================
@app.route("/about", methods=["GET", "POST"])
def about():
    if request.method == "POST":
        image = request.files['image']

        if image and image.filename != "":
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image.filename))

    return render_template("about.html")

 # CONTACT ==============
@app.route("/contact")
def contact():
    return render_template("contact.html")

# =========================
# FILTER PROPERTIES
# =========================
@app.route("/filter/<property_type>")
def filter_properties(property_type):
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM properties WHERE type = ?", (property_type,))
    properties = cursor.fetchall()

    conn.close()

    return render_template(
        "filtered_properties.html",
        properties=properties,
        property_type=property_type
    )


 ### Save Property
@app.route("/save-property/<int:id>")
def save_property(id):

    if not session.get("user"):
        return jsonify({"status": "login_required"})

    user_id = session["user"]

    conn = get_db_connection()

    existing = conn.execute(
        "SELECT * FROM saved_properties WHERE user_id=? AND property_id=?",
        (user_id, id)
    ).fetchone()

    if existing:
        conn.close()
        return jsonify({"status": "already_saved"})

    conn.execute(
        "INSERT INTO saved_properties (user_id, property_id) VALUES (?, ?)",
        (user_id, id)
    )

    conn.commit()
    conn.close()

    return jsonify({"status": "saved"})
# Save_Count ====
@app.context_processor
def inject_saved_count():
    if not session.get("user"):
        return dict(saved_count=0)

    conn = get_db_connection()
    count = conn.execute(
        "SELECT COUNT(*) FROM saved_properties WHERE user_id=?",
        (session["user"],)
    ).fetchone()[0]
    conn.close()

    return dict(saved_count=count)

# save===========
@app.route("/saved")
def saved_properties():

    if not session.get("user"):
        return redirect("/login")

    user_id = session["user"]

    conn = get_db_connection()

    properties = conn.execute("""
        SELECT p.*
        FROM properties p
        JOIN saved_properties s
        ON p.id = s.property_id
        WHERE s.user_id = ?
    """, (user_id,)).fetchall()

    conn.close()

    return render_template("saved.html", properties=properties)
# logout============
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# remove in save button========
@app.route("/remove-saved/<int:id>")
def remove_saved(id):

    if not session.get("user"):
        return redirect("/login")

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM saved_properties WHERE property_id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect("/saved")
#========login for payment
@app.route("/check-login")
def check_login():

    if not session.get("user"):
        return {"status": "login_required"}

    return {"status": "logged_in"}
# My order ==============
@app.route("/my-orders")
def my_orders():

    if "user" not in session:
        return redirect("/login")

    conn = get_db_connection()

    orders = conn.execute(
        "SELECT * FROM orders WHERE user_id=?",
        (session["user"],)
    ).fetchall()

    conn.close()

    return render_template("my_orders.html", orders=orders)
 
# =========================
# RUN APP
# =========================
if __name__ == "__main__":
    app.run(debug=True)