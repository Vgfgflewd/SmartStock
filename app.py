from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_
from datetime import datetime, date, timedelta
from config import Config
import os

db = SQLAlchemy()

class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    products = db.relationship("Product", backref="category", lazy=True)

class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    sku = db.Column(db.String(40), unique=True, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True)
    price = db.Column(db.Float, nullable=False, default=0)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    min_quantity = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Operation(db.Model):
    __tablename__ = "operations"
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    operation_type = db.Column(db.String(20), nullable=False)  # receipt / writeoff
    quantity = db.Column(db.Integer, nullable=False)
    note = db.Column(db.String(250), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    product = db.relationship("Product", backref="operations")

class Setting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    value = db.Column(db.String(250), nullable=False)

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    @app.context_processor
    def inject_globals():
        # Show the actual database backend used by this running application.
        database_label = "PostgreSQL" if db.engine.dialect.name == "postgresql" else "SQLite"
        return {"today": date.today(), "database_label": database_label}

    @app.route("/")
    def dashboard():
        total_products = Product.query.count()
        total_units = db.session.query(func.coalesce(func.sum(Product.quantity), 0)).scalar()
        low_stock = Product.query.filter(Product.quantity <= Product.min_quantity).count()
        stock_value = db.session.query(func.coalesce(func.sum(Product.quantity * Product.price), 0)).scalar()
        recent = Operation.query.order_by(Operation.created_at.desc()).limit(6).all()
        low_items = Product.query.filter(Product.quantity <= Product.min_quantity).order_by(Product.quantity.asc()).limit(5).all()
        return render_template("dashboard.html", total_products=total_products, total_units=total_units,
                               low_stock=low_stock, stock_value=stock_value, recent=recent, low_items=low_items)

    @app.route("/products")
    def products():
        q = request.args.get("q", "").strip()
        category_id = request.args.get("category", type=int)
        query = Product.query
        if q:
            query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.sku.ilike(f"%{q}%")))
        if category_id:
            query = query.filter_by(category_id=category_id)
        items = query.order_by(Product.name.asc()).all()
        categories = Category.query.order_by(Category.name.asc()).all()
        return render_template("products.html", products=items, categories=categories, q=q, selected_category=category_id)

    @app.route("/products/add", methods=["GET", "POST"])
    @app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
    def product_form(product_id=None):
        product = Product.query.get_or_404(product_id) if product_id else None
        categories = Category.query.order_by(Category.name.asc()).all()
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            sku = request.form.get("sku", "").strip()
            try:
                price = float(request.form.get("price", "0"))
                quantity = int(request.form.get("quantity", "0"))
                min_quantity = int(request.form.get("min_quantity", "5"))
                category_id = request.form.get("category_id", type=int)
            except ValueError:
                flash("Проверьте правильность цены и количества.", "error")
                return render_template("product_form.html", product=product, categories=categories)
            if not name or not sku or price < 0 or quantity < 0 or min_quantity < 0:
                flash("Заполните название и артикул. Числовые значения не могут быть отрицательными.", "error")
                return render_template("product_form.html", product=product, categories=categories)
            duplicate = Product.query.filter_by(sku=sku).first()
            if duplicate and (not product or duplicate.id != product.id):
                flash("Товар с таким артикулом уже существует.", "error")
                return render_template("product_form.html", product=product, categories=categories)
            if product:
                product.name, product.sku = name, sku
                product.price, product.min_quantity = price, min_quantity
                product.category_id = category_id or None
                # Initial quantity can be set on edit, but movements should normally use receipt/write-off.
                product.quantity = quantity
                flash("Карточка товара обновлена.", "success")
            else:
                product = Product(name=name, sku=sku, category_id=category_id or None,
                                  price=price, quantity=quantity, min_quantity=min_quantity)
                db.session.add(product)
                flash("Товар добавлен в каталог.", "success")
            db.session.commit()
            return redirect(url_for("products"))
        return render_template("product_form.html", product=product, categories=categories)

    @app.route("/products/<int:product_id>/delete", methods=["POST"])
    def delete_product(product_id):
        product = Product.query.get_or_404(product_id)
        if product.operations:
            flash("Нельзя удалить товар, по которому уже есть складские операции. Можно оставить его в каталоге.", "error")
        else:
            db.session.delete(product)
            db.session.commit()
            flash("Товар удален.", "success")
        return redirect(url_for("products"))

    @app.route("/operations")
    def operations():
        items = Operation.query.order_by(Operation.created_at.desc()).limit(200).all()
        return render_template("operations.html", operations=items)

    @app.route("/operations/new", methods=["GET", "POST"])
    def new_operation():
        products = Product.query.order_by(Product.name.asc()).all()
        if request.method == "POST":
            product_id = request.form.get("product_id", type=int)
            op_type = request.form.get("operation_type", "")
            quantity = request.form.get("quantity", type=int)
            note = request.form.get("note", "").strip()
            product = Product.query.get(product_id) if product_id else None
            if not product or op_type not in ("receipt", "writeoff") or not quantity or quantity <= 0:
                flash("Выберите товар и укажите корректное количество.", "error")
            elif op_type == "writeoff" and quantity > product.quantity:
                flash(f"Недостаточно товара на складе. Доступно: {product.quantity}.", "error")
            else:
                if op_type == "receipt":
                    product.quantity += quantity
                else:
                    product.quantity -= quantity
                db.session.add(Operation(product_id=product.id, operation_type=op_type,
                                         quantity=quantity, note=note))
                db.session.commit()
                flash("Складская операция успешно зарегистрирована.", "success")
                return redirect(url_for("operations"))
        return render_template("operation_form.html", products=products)

    @app.route("/analytics")
    def analytics():
        products = Product.query.order_by(Product.quantity.asc()).all()
        receipts = db.session.query(func.coalesce(func.sum(Operation.quantity), 0)).filter_by(operation_type="receipt").scalar()
        writeoffs = db.session.query(func.coalesce(func.sum(Operation.quantity), 0)).filter_by(operation_type="writeoff").scalar()
        labels = []
        receipt_data = []
        writeoff_data = []
        for offset in range(6, -1, -1):
            day = date.today() - timedelta(days=offset)
            labels.append(day.strftime("%d.%m"))
            start = datetime.combine(day, datetime.min.time())
            end = start + timedelta(days=1)
            r = db.session.query(func.coalesce(func.sum(Operation.quantity), 0)).filter(
                Operation.operation_type == "receipt", Operation.created_at >= start, Operation.created_at < end).scalar()
            w = db.session.query(func.coalesce(func.sum(Operation.quantity), 0)).filter(
                Operation.operation_type == "writeoff", Operation.created_at >= start, Operation.created_at < end).scalar()
            receipt_data.append(int(r))
            writeoff_data.append(int(w))
        return render_template("analytics.html", products=products, receipts=receipts, writeoffs=writeoffs,
                               labels=labels, receipt_data=receipt_data, writeoff_data=writeoff_data)

    @app.route("/categories", methods=["POST"])
    def add_category():
        name = request.form.get("name", "").strip()
        if not name:
            flash("Введите название категории.", "error")
        elif Category.query.filter(func.lower(Category.name) == name.lower()).first():
            flash("Такая категория уже существует.", "error")
        else:
            db.session.add(Category(name=name))
            db.session.commit()
            flash("Категория добавлена.", "success")
        return redirect(request.referrer or url_for("products"))

    with app.app_context():
        os.makedirs(os.path.join(os.path.dirname(__file__), "database"), exist_ok=True)
        db.create_all()
        # Demo data is inserted only for a new, empty database.
        # Set SMARTSTOCK_SKIP_SEED=1 when running the SQLite migration utility.
        if os.environ.get("SMARTSTOCK_SKIP_SEED") != "1":
            if Category.query.count() == 0:
                category_names = ["Электроника", "Бытовые товары", "Канцелярия", "Продукты"]
                categories_by_name = {}
                for category_name in category_names:
                    category = Category(name=category_name)
                    db.session.add(category)
                    categories_by_name[category_name] = category
                db.session.flush()
            else:
                categories_by_name = {c.name: c for c in Category.query.all()}

            if Product.query.count() == 0:
                samples = [
                    Product(name="Беспроводная мышь", sku="EL-001", category=categories_by_name.get("Электроника"), price=1290, quantity=24, min_quantity=5),
                    Product(name="Клавиатура механическая", sku="EL-002", category=categories_by_name.get("Электроника"), price=4590, quantity=8, min_quantity=4),
                    Product(name="Блокнот A5", sku="OF-014", category=categories_by_name.get("Канцелярия"), price=180, quantity=3, min_quantity=10),
                    Product(name="Лампа настольная", sku="HM-022", category=categories_by_name.get("Бытовые товары"), price=2190, quantity=15, min_quantity=5),
                    Product(name="Кабель USB-C", sku="EL-019", category=categories_by_name.get("Электроника"), price=490, quantity=2, min_quantity=8),
                ]
                db.session.add_all(samples)
            db.session.commit()
    return app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
