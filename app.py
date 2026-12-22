import os
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-me")
db_url = os.environ.get("DATABASE_URL", "sqlite:///tradeport.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
db = SQLAlchemy(app)
login = LoginManager(app)
login.login_view = "login_page"

STATUSES = ["Booked", "In transit", "At customs", "Delivered"]


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    hs_code = db.Column(db.String(12), nullable=False)
    unit_price = db.Column(db.Float, nullable=False)


class Shipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    direction = db.Column(db.String(10), nullable=False)  # Export / Import
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product = db.relationship("Product")
    quantity = db.Column(db.Integer, nullable=False)
    partner = db.Column(db.String(120), nullable=False)
    country = db.Column(db.String(60), nullable=False)
    incoterm = db.Column(db.String(5), default="FOB")
    status = db.Column(db.String(20), default="Booked")
    eta = db.Column(db.Date)

    @property
    def value(self):
        return self.quantity * self.product.unit_price


@login.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))


@app.route("/")
@login_required
def dashboard():
    ships = (
        Shipment.query.filter_by(owner_id=current_user.id)
        .order_by(Shipment.id.desc())
        .all()
    )
    tot = lambda d: sum(s.value for s in ships if s.direction == d)
    return render_template(
        "dashboard.html",
        ships=ships[:6],
        n=len(ships),
        exp=tot("Export"),
        imp=tot("Import"),
        open_=sum(1 for s in ships if s.status != "Delivered"),
    )


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if request.method == "POST":
        u = User.query.filter_by(email=request.form["email"].strip().lower()).first()
        if u and check_password_hash(u.password_hash, request.form["password"]):
            login_user(u)
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.")
    return render_template("login.html", mode="login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        if len(request.form["password"]) < 8:
            flash("Use a password of at least 8 characters.")
        elif User.query.filter_by(email=email).first():
            flash("That email already has an account. Log in instead.")
        else:
            u = User(
                company=request.form["company"],
                email=email,
                password_hash=generate_password_hash(request.form["password"]),
            )
            db.session.add(u)
            db.session.commit()
            login_user(u)
            return redirect(url_for("dashboard"))
    return render_template("login.html", mode="register")


@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("login_page"))


@app.route("/products", methods=["GET", "POST"])
@login_required
def products():
    if request.method == "POST":
        db.session.add(
            Product(
                owner_id=current_user.id,
                name=request.form["name"],
                hs_code=request.form["hs_code"],
                unit_price=float(request.form["unit_price"]),
            )
        )
        db.session.commit()
        flash("Product added.")
        return redirect(url_for("products"))
    return render_template(
        "products.html", items=Product.query.filter_by(owner_id=current_user.id).all()
    )


@app.route("/shipments", methods=["GET", "POST"])
@login_required
def shipments():
    prods = Product.query.filter_by(owner_id=current_user.id).all()
    if request.method == "POST":
        db.session.add(
            Shipment(
                owner_id=current_user.id,
                direction=request.form["direction"],
                product_id=int(request.form["product_id"]),
                quantity=int(request.form["quantity"]),
                partner=request.form["partner"],
                country=request.form["country"],
                incoterm=request.form["incoterm"],
                eta=date.fromisoformat(request.form["eta"])
                if request.form["eta"]
                else None,
            )
        )
        db.session.commit()
        flash("Shipment booked.")
        return redirect(url_for("shipments"))
    items = (
        Shipment.query.filter_by(owner_id=current_user.id)
        .order_by(Shipment.id.desc())
        .all()
    )
    return render_template(
        "shipments.html", items=items, prods=prods, statuses=STATUSES
    )


@app.route("/shipments/<int:sid>/status", methods=["POST"])
@login_required
def set_status(sid):
    s = Shipment.query.filter_by(id=sid, owner_id=current_user.id).first_or_404()
    if request.form["status"] in STATUSES:
        s.status = request.form["status"]
        db.session.commit()
    return redirect(url_for("shipments"))


def seed():
    if User.query.first():
        return
    u = User(
        company="Deccan Spice Exports (demo)",
        email="demo@tradeport.test",
        password_hash=generate_password_hash("demo1234"),
    )
    db.session.add(u)
    db.session.commit()
    ps = [
        Product(owner_id=u.id, name=n, hs_code=h, unit_price=p)
        for n, h, p in [
            ("Guntur red chilli, 25 kg bag", "0904.21", 38.0),
            ("Basmati rice, 50 kg bag", "1006.30", 45.0),
            ("Cotton yarn, 100 kg bale", "5205.12", 210.0),
        ]
    ]
    db.session.add_all(ps)
    db.session.commit()
    rows = [
        ("Export", 0, 400, "Al Noor Foods", "UAE", "CIF", "In transit", 12),
        ("Export", 1, 900, "Hana Trading", "Singapore", "FOB", "At customs", 5),
        ("Import", 2, 60, "Shenzhen Textile Co", "China", "CIF", "Booked", 30),
        ("Export", 0, 250, "Gulf Spice LLC", "Saudi Arabia", "FOB", "Delivered", -10),
    ]
    from datetime import timedelta

    for d, pi, q, partner, c, inc, st, off in rows:
        db.session.add(
            Shipment(
                owner_id=u.id,
                direction=d,
                product_id=ps[pi].id,
                quantity=q,
                partner=partner,
                country=c,
                incoterm=inc,
                status=st,
                eta=date.today() + timedelta(days=off),
            )
        )
    db.session.commit()


with app.app_context():
    db.create_all()
    seed()

if __name__ == "__main__":
    app.run(debug=True)
