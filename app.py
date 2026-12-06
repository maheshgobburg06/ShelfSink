from flask import Flask, render_template, request, redirect, url_for, session
from database import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "shelfsink_secret_key"


@app.route("/")
def home():
    return redirect(url_for("login"))


# Register
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form["name"]
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        db = get_db_connection()
        cursor = db.cursor()

        try:
            query = """
                INSERT INTO users (name, username, email, password)
                VALUES (%s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (name, username, email, hashed_password)
            )

            db.commit()

            return redirect(url_for("login"))

        except Exception as e:
            db.rollback()
            return f"Registration failed: {e}"

        finally:
            cursor.close()
            db.close()

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        query = "SELECT * FROM users WHERE username = %s"
        cursor.execute(query, (username,))

        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["name"] = user["name"]

            return redirect(url_for("dashboard"))

        return "Invalid username or password"

    return render_template("login.html")


# Dashboard
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor()

    # Total items
    cursor.execute("SELECT COUNT(*) FROM items")
    total_items = cursor.fetchone()[0]

    # Total categories
    cursor.execute("SELECT COUNT(*) FROM categories")
    total_categories = cursor.fetchone()[0]

    # Total suppliers
    cursor.execute("SELECT COUNT(*) FROM suppliers")
    total_suppliers = cursor.fetchone()[0]

    # Low stock items
    cursor.execute("""
        SELECT COUNT(*)
        FROM items
        WHERE quantity <= minimum_stock
    """)
    low_stock = cursor.fetchone()[0]

    cursor.close()
    db.close()

    return render_template(
        "dashboard.html",
        name=session["name"],
        total_items=total_items,
        total_categories=total_categories,
        total_suppliers=total_suppliers,
        low_stock=low_stock
    )

@app.route("/items/add", methods=["GET", "POST"])
def add_item():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == "POST":

        item_name = request.form["item_name"]
        category_id = request.form["category_id"]
        supplier_id = request.form["supplier_id"]
        quantity = request.form["quantity"]
        unit_price = request.form["unit_price"]
        minimum_stock = request.form["minimum_stock"]

        query = """
            INSERT INTO items
            (item_name, category_id, supplier_id, quantity, unit_price, minimum_stock)
            VALUES (%s, %s, %s, %s, %s, %s)
        """

        cursor.execute(
            query,
            (
                item_name,
                category_id,
                supplier_id,
                quantity,
                unit_price,
                minimum_stock
            )
        )

        db.commit()

        cursor.close()
        db.close()

        return redirect(url_for("items"))

    # Get categories
    cursor.execute(
        "SELECT * FROM categories ORDER BY category_name"
    )

    categories = cursor.fetchall()

    # Get suppliers
    cursor.execute(
        "SELECT * FROM suppliers ORDER BY supplier_name"
    )

    suppliers = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "add_item.html",
        name=session["name"],
        categories=categories,
        suppliers=suppliers
    )

@app.route("/items")
def items():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    query = """
        SELECT
            items.item_id,
            items.item_name,
            categories.category_name,
            suppliers.supplier_name,
            items.quantity,
            items.unit_price,
            items.minimum_stock
        FROM items
        JOIN categories
            ON items.category_id = categories.category_id
        LEFT JOIN suppliers
            ON items.supplier_id = suppliers.supplier_id
        ORDER BY items.item_id DESC
    """

    cursor.execute(query)
    items_data = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "items.html",
        name=session["name"],
        items=items_data
    )

@app.route("/items/edit/<int:item_id>", methods=["GET", "POST"]) 
def edit_item(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == "POST":
        item_name = request.form["item_name"]
        category_id = request.form["category_id"]
        supplier_id = request.form["supplier_id"]
        quantity = request.form["quantity"]
        unit_price = request.form["unit_price"]
        minimum_stock = request.form["minimum_stock"]

        query = """
            UPDATE items
            SET item_name = %s,
                category_id = %s,
                supplier_id = %s,
                quantity = %s,
                unit_price = %s,
                minimum_stock = %s
            WHERE item_id = %s
        """

        cursor.execute(query, (
            item_name,
            category_id,
            supplier_id,
            quantity,
            unit_price,
            minimum_stock,
            item_id
        ))

        db.commit()
        cursor.close()
        db.close()

        return redirect(url_for("items"))

    cursor.execute(
        "SELECT * FROM items WHERE item_id = %s",
        (item_id,)
    )
    item = cursor.fetchone()

    cursor.execute(
        "SELECT * FROM categories ORDER BY category_name"
    )
    categories = cursor.fetchall()

    cursor.execute(
        "SELECT * FROM suppliers ORDER BY supplier_name"
    )
    suppliers = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "edit_item.html",
        name=session["name"],
        item=item,
        categories=categories,
        suppliers=suppliers
    )
@app.route("/items/delete/<int:item_id>")
def delete_item(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor()

    try:
        cursor.execute(
            "DELETE FROM items WHERE item_id = %s",
            (item_id,)
        )
        db.commit()
    except Exception as e:
        db.rollback()
        return f"Cannot delete item: {e}"
    finally:
        cursor.close()
        db.close()

    return redirect(url_for("items"))

@app.route("/categories")
def categories():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM categories
        ORDER BY category_id DESC
    """)

    categories_data = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "categories.html",
        name=session["name"],
        categories=categories_data
    )

@app.route("/categories/add", methods=["GET", "POST"])
def add_category():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        category_name = request.form["category_name"]
        description = request.form["description"]

        db = get_db_connection()
        cursor = db.cursor()

        try:
            cursor.execute("""
                INSERT INTO categories
                (category_name, description)
                VALUES (%s, %s)
            """, (category_name, description))

            db.commit()

        except Exception as e:
            db.rollback()
            return f"Category could not be added: {e}"

        finally:
            cursor.close()
            db.close()

        return redirect(url_for("categories"))

    return render_template(
        "add_category.html",
        name=session["name"]
    )

    

@app.route("/categories/edit/<int:category_id>",
           methods=["GET", "POST"])
def edit_category(category_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == "POST":

        category_name = request.form["category_name"]
        description = request.form["description"]

        cursor.execute("""
            UPDATE categories
            SET category_name = %s,
                description = %s
            WHERE category_id = %s
        """, (
            category_name,
            description,
            category_id
        ))

        db.commit()

        cursor.close()
        db.close()

        return redirect(url_for("categories"))

    cursor.execute("""
        SELECT *
        FROM categories
        WHERE category_id = %s
    """, (category_id,))

    category = cursor.fetchone()

    cursor.close()
    db.close()

    return render_template(
        "edit_category.html",
        name=session["name"],
        category=category
    )

@app.route("/categories/delete/<int:category_id>")
def delete_category(category_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor()

    try:
        cursor.execute("""
            DELETE FROM categories
            WHERE category_id = %s
        """, (category_id,))

        db.commit()

    except Exception as e:
        db.rollback()
        return f"Category cannot be deleted: {e}"

    finally:
        cursor.close()
        db.close()

    return redirect(url_for("categories"))


@app.route("/suppliers")
def suppliers():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM suppliers
        ORDER BY supplier_id DESC
    """)

    suppliers_data = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "suppliers.html",
        name=session["name"],
        suppliers=suppliers_data
    )

@app.route("/suppliers/add", methods=["GET", "POST"])
def add_supplier():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        supplier_name = request.form["supplier_name"]
        contact = request.form["contact"]
        email = request.form["email"]
        address = request.form["address"]

        db = get_db_connection()
        cursor = db.cursor()

        try:
            cursor.execute("""
                INSERT INTO suppliers
                (supplier_name, contact, email, address)
                VALUES (%s, %s, %s, %s)
            """, (
                supplier_name,
                contact,
                email,
                address
            ))

            db.commit()

        except Exception as e:
            db.rollback()
            return f"Supplier could not be added: {e}"

        finally:
            cursor.close()
            db.close()

        return redirect(url_for("suppliers"))

    return render_template(
        "add_supplier.html",
        name=session["name"]
    )

@app.route("/suppliers/edit/<int:supplier_id>",
           methods=["GET", "POST"])
def edit_supplier(supplier_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == "POST":

        supplier_name = request.form["supplier_name"]
        contact = request.form["contact"]
        email = request.form["email"]
        address = request.form["address"]

        cursor.execute("""
            UPDATE suppliers
            SET supplier_name = %s,
                contact = %s,
                email = %s,
                address = %s
            WHERE supplier_id = %s
        """, (
            supplier_name,
            contact,
            email,
            address,
            supplier_id
        ))

        db.commit()

        cursor.close()
        db.close()

        return redirect(url_for("suppliers"))

    cursor.execute("""
        SELECT *
        FROM suppliers
        WHERE supplier_id = %s
    """, (supplier_id,))

    supplier = cursor.fetchone()

    cursor.close()
    db.close()

    return render_template(
        "edit_supplier.html",
        name=session["name"],
        supplier=supplier
    )

@app.route("/suppliers/delete/<int:supplier_id>")
def delete_supplier(supplier_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor()

    try:
        cursor.execute("""
            DELETE FROM suppliers
            WHERE supplier_id = %s
        """, (supplier_id,))

        db.commit()

    except Exception as e:
        db.rollback()
        return f"Supplier cannot be deleted: {e}"

    finally:
        cursor.close()
        db.close()

    return redirect(url_for("suppliers"))

@app.route("/stock", methods=["GET", "POST"])
def stock():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if request.method == "POST":

        item_id = request.form["item_id"]
        transaction_type = request.form["transaction_type"]
        quantity = int(request.form["quantity"])

        if quantity <= 0:
            return "Quantity must be greater than 0"

        # Get current stock
        cursor.execute("""
            SELECT quantity
            FROM items
            WHERE item_id = %s
        """, (item_id,))

        item = cursor.fetchone()

        if not item:
            cursor.close()
            db.close()
            return "Item not found"

        current_quantity = item["quantity"]

        # Stock Out check
        if transaction_type == "OUT" and quantity > current_quantity:
            cursor.close()
            db.close()
            return "Not enough stock available"

        # Update item quantity
        if transaction_type == "IN":

            new_quantity = current_quantity + quantity

        else:

            new_quantity = current_quantity - quantity

        cursor.execute("""
            UPDATE items
            SET quantity = %s
            WHERE item_id = %s
        """, (new_quantity, item_id))

        # Record transaction
        cursor.execute("""
            INSERT INTO stock_transactions
            (item_id, user_id, transaction_type, quantity)
            VALUES (%s, %s, %s, %s)
        """, (
            item_id,
            session["user_id"],
            transaction_type,
            quantity
        ))

        db.commit()

        cursor.close()
        db.close()

        return redirect(url_for("stock"))

    # Get items
    cursor.execute("""
        SELECT item_id, item_name, quantity
        FROM items
        ORDER BY item_name
    """)

    items_data = cursor.fetchall()

    # Get transactions
    cursor.execute("""
        SELECT
            stock_transactions.transaction_id,
            items.item_name,
            users.name,
            stock_transactions.transaction_type,
            stock_transactions.quantity,
            stock_transactions.transaction_date
        FROM stock_transactions
        JOIN items
            ON stock_transactions.item_id = items.item_id
        JOIN users
            ON stock_transactions.user_id = users.user_id
        ORDER BY stock_transactions.transaction_id DESC
    """)

    transactions = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "stock.html",
        name=session["name"],
        items=items_data,
        transactions=transactions
    )

@app.route("/reports")
def reports():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Total items
    cursor.execute("SELECT COUNT(*) AS total FROM items")
    total_items = cursor.fetchone()["total"]

    # Total stock quantity
    cursor.execute("SELECT COALESCE(SUM(quantity), 0) AS total FROM items")
    total_stock = cursor.fetchone()["total"]

    # Total categories
    cursor.execute("SELECT COUNT(*) AS total FROM categories")
    total_categories = cursor.fetchone()["total"]

    # Total suppliers
    cursor.execute("SELECT COUNT(*) AS total FROM suppliers")
    total_suppliers = cursor.fetchone()["total"]

    # Low stock items
    cursor.execute("""
        SELECT *
        FROM items
        WHERE quantity <= minimum_stock
        ORDER BY quantity ASC
    """)

    low_stock_items = cursor.fetchall()

    # Recent transactions
    cursor.execute("""
        SELECT
            stock_transactions.transaction_id,
            items.item_name,
            users.name,
            stock_transactions.transaction_type,
            stock_transactions.quantity,
            stock_transactions.transaction_date
        FROM stock_transactions
        JOIN items
            ON stock_transactions.item_id = items.item_id
        JOIN users
            ON stock_transactions.user_id = users.user_id
        ORDER BY stock_transactions.transaction_id DESC
        LIMIT 10
    """)

    recent_transactions = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "reports.html",
        name=session["name"],
        total_items=total_items,
        total_stock=total_stock,
        total_categories=total_categories,
        total_suppliers=total_suppliers,
        low_stock_items=low_stock_items,
        recent_transactions=recent_transactions
    )

# Logout
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)