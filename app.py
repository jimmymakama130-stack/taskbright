import os
import uuid
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

from dotenv import load_dotenv

from flask import Flask, render_template, redirect, url_for, request, flash, abort, send_from_directory

from flask_sqlalchemy import SQLAlchemy

from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

app = Flask(__name__)
os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "taskbright-super-secret-key-change-this"
)

database_url = os.getenv("DATABASE_URL", "sqlite:///instance/taskbright.db").strip()
if database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
if database_url.startswith("postgresql+psycopg://"):
    database_url = database_url.split("?")[0]
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

DEPOSIT_FOLDER = os.path.join(UPLOAD_FOLDER, "deposits")
SUBMISSION_FOLDER = os.path.join(UPLOAD_FOLDER, "submissions")
PROFILE_FOLDER = os.path.join(UPLOAD_FOLDER, "profile")

os.makedirs(DEPOSIT_FOLDER, exist_ok=True)
os.makedirs(SUBMISSION_FOLDER, exist_ok=True)
os.makedirs(PROFILE_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "webp"
}

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

db = SQLAlchemy(app)

login_manager = LoginManager()

login_manager.init_app(app)

login_manager.login_view = "login"

login_manager.login_message = "Please login first."

login_manager.login_message_category = "warning"
def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def generate_filename(filename):
    extension = filename.rsplit(".", 1)[1].lower()
    return f"{uuid.uuid4().hex}.{extension}"
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
@app.context_processor
def inject_site_name():
    return {
        "SITE_NAME": "TaskBright"
    }
def save_image(file, folder):
    if not file:
        return None

    if not allowed_file(file.filename):
        return None

    filename = generate_filename(file.filename)

    file.save(os.path.join(folder, filename))

    return filename
# ==========================
# Helper Functions
# ==========================

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def generate_filename(filename):
    extension = filename.rsplit(".", 1)[1].lower()
    return f"{uuid.uuid4().hex}.{extension}"


def save_image(file, folder):
    if not file:
        return None

    if file.filename == "":
        return None

    if not allowed_file(file.filename):
        return None

    filename = generate_filename(file.filename)

    file.save(os.path.join(folder, filename))

    return filename


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.context_processor
def inject_site_name():
    return {
        "SITE_NAME": "TaskBright",
        "CURRENT_YEAR": datetime.now().year
    }


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_server_error(error):
    db.session.rollback()
    return render_template("500.html"), 500
from datetime import datetime, timedelta

def auto_approve_submissions():

    deadline = datetime.utcnow() - timedelta(hours=24)

    submissions = TaskSubmission.query.filter(
        TaskSubmission.status == "Pending",
        TaskSubmission.submitted_at <= deadline
    ).all()

    for submission in submissions:

        submission.status = "Approved"
        submission.reviewed_at = datetime.utcnow()

        submission.worker.task_balance += submission.task.worker_reward

        submission.task.workers_completed += 1

        if submission.task.workers_completed >= submission.task.workers_needed:
            submission.task.status = "Completed"

        add_transaction(
            user_id=submission.worker.id,
            transaction_type="Task Reward",
            wallet="Task Wallet",
            amount=submission.task.worker_reward,
            description=f"Automatic approval for '{submission.task.title}'"
        )

        add_notification(
            user_id=submission.worker.id,
            title="Task Automatically Approved",
            message=f"Your submission for '{submission.task.title}' was automatically approved after 24 hours."
        )

    db.session.commit()

# =====================================================
# DATABASE MODELS
# =====================================================

class User(UserMixin, db.Model):

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    referral_code = db.Column(
        db.String(30),
        unique=True
    )

    referred_by = db.Column(
        db.String(30)
    )

    is_admin = db.Column(
        db.Boolean,
        default=False
    )

    is_active_account = db.Column(
        db.Boolean,
        default=False
    )

    is_banned = db.Column(
        db.Boolean,
        default=False
    )

    deposit_balance = db.Column(
        db.Float,
        default=0
    )

    task_balance = db.Column(
        db.Float,
        default=0
    )

    referral_balance = db.Column(
        db.Float,
        default=0
    )

    total_tasks_created = db.Column(
        db.Integer,
        default=0
    )

    total_tasks_completed = db.Column(
        db.Integer,
        default=0
    )

    total_referrals = db.Column(
        db.Integer,
        default=0
    )

    profile_picture = db.Column(
        db.String(255),
        default="default.png"
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(
            self.password,
            password
        )

    def __repr__(self):
        return f"<User {self.username}>"
class Activation(db.Model):

    __tablename__ = "activations"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    screenshot = db.Column(
        db.String(255),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        default=300
    )

    status = db.Column(
        db.String(20),
        default="Pending"
    )

    reviewed_by = db.Column(
        db.Integer,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="activations"
    )
class Deposit(db.Model):

    __tablename__ = "deposits"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

    screenshot = db.Column(
        db.String(255),
        nullable=False
    )

    payment_bank_name = db.Column(
        db.String(100)
    )

    payment_account_name = db.Column(
        db.String(150)
    )

    status = db.Column(
        db.String(20),
        default="Pending"
    )

    admin_note = db.Column(
        db.Text
    )

    approved_at = db.Column(
        db.DateTime
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="deposits"
    )

    def approve(self):
        if self.status != "Approved":
            self.status = "Approved"
            self.user.deposit_balance += self.amount
            self.approved_at = datetime.utcnow()

    def reject(self, reason=None):
        self.status = "Rejected"
        self.admin_note = reason
class Task(db.Model):

    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)

    creator_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    task_type = db.Column(
        db.String(100),
        nullable=False
    )

    title = db.Column(
        db.String(200),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    task_link = db.Column(
        db.Text,
        nullable=False
    )

    worker_reward = db.Column(
        db.Float,
        nullable=False
    )

    website_fee = db.Column(
        db.Float,
        nullable=False
    )

    total_cost = db.Column(
        db.Float,
        nullable=False
    )

    workers_needed = db.Column(
        db.Integer,
        nullable=False
    )

    workers_completed = db.Column(
        db.Integer,
        default=0
    )

    status = db.Column(
        db.String(20),
        default="Active"
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    creator = db.relationship(
        "User",
        backref="tasks_created"
    )
class TaskSubmission(db.Model):

    __tablename__ = "task_submissions"

    id = db.Column(db.Integer, primary_key=True)

    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id"),
        nullable=False
    )

    worker_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    task_username = db.Column(
        db.String(100),
        nullable=False
    )

    screenshot = db.Column(
        db.String(255),
        nullable=False
    )

    note = db.Column(
        db.Text
    )

    status = db.Column(
        db.String(20),
        default="Pending"
    )

    rejection_reason = db.Column(
        db.Text
    )

    reviewed_at = db.Column(
        db.DateTime
    )

    submitted_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    task = db.relationship(
        "Task",
        backref="submissions"
    )

    worker = db.relationship(
        "User",
        backref="submissions"
    )
class Withdrawal(db.Model):

    __tablename__ = "withdrawals"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    wallet = db.Column(
        db.String(30),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

    bank_name = db.Column(
        db.String(100),
        nullable=False
    )

    account_name = db.Column(
        db.String(150),
        nullable=False
    )

    account_number = db.Column(
        db.String(20),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="Pending"
    )

    rejection_reason = db.Column(
        db.Text
    )

    approved_at = db.Column(
        db.DateTime
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="withdrawals"
    )
class WebsiteSettings(db.Model):

    __tablename__ = "website_settings"

    id = db.Column(db.Integer, primary_key=True)

    website_name = db.Column(
        db.String(100),
        default="TaskBright"
    )

    activation_fee = db.Column(
        db.Float,
        default=300
    )

    minimum_deposit = db.Column(
        db.Float,
        default=200
    )

    deposit_fee_percent = db.Column(
        db.Float,
        default=4
    )

    minimum_task_withdrawal = db.Column(
        db.Float,
        default=400
    )

    maximum_task_withdrawal = db.Column(
        db.Float,
        default=5000
    )

    minimum_referral_withdrawal = db.Column(
        db.Float,
        default=300
    )

    maximum_referral_withdrawal = db.Column(
        db.Float,
        default=7000
    )

    referral_reward = db.Column(
        db.Float,
        default=100
    )

    payment_bank = db.Column(
        db.String(50),
        default="PalmPay"
    )

    payment_account_name = db.Column(
        db.String(100),
        default="Laraba Elisha"
    )

    payment_account_number = db.Column(
        db.String(30),
        default="9034960760"
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
class Referral(db.Model):

    __tablename__ = "referrals"

    id = db.Column(db.Integer, primary_key=True)

    referrer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    referred_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    reward = db.Column(
        db.Float,
        default=100
    )

    reward_paid = db.Column(
        db.Boolean,
        default=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    referrer = db.relationship(
        "User",
        foreign_keys=[referrer_id],
        backref="referrals_made"
    )

    referred_user = db.relationship(
        "User",
        foreign_keys=[referred_user_id],
        backref="referred_by_user"
    )
# =====================================================
# TRANSACTION MODEL
# =====================================================

class Transaction(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    transaction_type = db.Column(
        db.String(50),
        nullable=False
    )

    wallet = db.Column(
        db.String(30),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

    description = db.Column(
        db.Text
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="transactions"
    )
# =====================================================
# CREATE DATABASE TABLES
# =====================================================

# =====================================================
# DATABASE INITIALIZATION
# =====================================================

def create_default_settings():

    settings = WebsiteSettings.query.first()

    if settings is None:
        settings = WebsiteSettings(
            website_name="TaskBright",
            activation_fee=300,
            referral_reward=100,
            minimum_deposit=200,
            deposit_fee_percent=4,
            minimum_task_withdrawal=250,
            maximum_task_withdrawal=2000,
            minimum_referral_withdrawal=500,
            maximum_referral_withdrawal=2500,
            payment_bank="Opay",
            payment_account_name="TaskBright",
            payment_account_number="0000000000"
        )

        db.session.add(settings)

        db.session.commit()
# =====================================================
with app.app_context():
    db.create_all()
    create_default_settings()

    admin = User.query.filter_by(email="admintask@gmail.com").first()
    if admin is None:
        admin = User(email="admintask@gmail.com", username="TaskBright Admin", is_admin=True)
        admin.set_password("admin@9090")
        db.session.add(admin)
        db.session.commit()
    elif not admin.is_admin:
        admin.is_admin = True
        admin.set_password("admin@9090")
        db.session.commit()

    admin = User.query.filter_by(email="admintask@gmail.com").first()

    if admin is None:
        admin = User(
            email="admintask@gmail.com",
            username="TaskBright Admin",
            is_admin=True
        )
        admin.set_password("admin@9090")
        db.session.add(admin)
        db.session.commit()
    elif not admin.is_admin:
        admin.is_admin = True
        admin.set_password("admin@9090")
        db.session.commit()

# NOTIFICATION HELPER
# =====================================================

def add_notification(
    user_id,
    title,
    message
):

    notification = Notification(
        user_id=user_id,
        title=title,
        message=message
    )

    db.session.add(notification)
# =====================================================
# TRANSACTION HELPER
# =====================================================

def add_transaction(
    user_id,
    transaction_type,
    wallet,
    amount,
    description
):

    transaction = Transaction(
        user_id=user_id,
        transaction_type=transaction_type,
        wallet=wallet,
        amount=amount,
        description=description
    )

    db.session.add(transaction)
class AirtimePurchase(db.Model):
    __tablename__ = "airtime_purchases"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    phone = db.Column(
        db.String(20),
        nullable=False
    )

    network = db.Column(
        db.String(30),
        nullable=False
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

    service_fee = db.Column(
        db.Float,
        default=0
    )

    total_amount = db.Column(
        db.Float,
        default=0
    )

    wallet = db.Column(
        db.String(30),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="Pending"
    )

    rejection_reason = db.Column(
        db.Text
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    approved_at = db.Column(
        db.DateTime
    )

    user = db.relationship(
        "User",
        backref="airtime_purchases"
    )


@app.route("/notifications")
@login_required
def notifications():

    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Notification.created_at.desc()
    ).all()

    unread_count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()

    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update(
        {
            "is_read": True
        }
    )

    db.session.commit()

    return render_template(
        "notifications.html",
        notifications=notifications,
        unread_count=unread_count
    )
# =====================================================
# NOTIFICATION MODEL
# =====================================================

class Notification(db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    message = db.Column(
        db.Text,
        nullable=False
    )

    is_read = db.Column(
        db.Boolean,
        default=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="notifications"
    )
# =====================================================
# HOME PAGE
# =====================================================

@app.route("/")
def index():

    settings = WebsiteSettings.query.first()

    return render_template(
        "index.html",
        settings=settings
    )

# =====================================================
# REGISTER
# =====================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        referral_code = request.form.get("referral_code", "").strip()

        if not username or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Gmail address already exists.", "danger")
            return redirect(url_for("register"))

        user = User(
            username=username,
            email=email,
            referral_code=uuid.uuid4().hex[:8].upper(),
            referred_by=referral_code if referral_code else None
        )

        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash("Registration successful. Please login.", "success")

        return redirect(url_for("login"))

    return render_template("register.html")

# =====================================================
# LOGIN
# =====================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user is None:
            flash("Invalid Gmail or password.", "danger")
            return redirect(url_for("login"))

        if not user.check_password(password):
            flash("Invalid Gmail or password.", "danger")
            return redirect(url_for("login"))

        if user.is_banned:
            flash("Your account has been suspended. Contact support.", "danger")
            return redirect(url_for("login"))

        login_user(user)

        flash(f"Welcome back, {user.username}!", "success")

        return redirect(url_for("dashboard"))

    return render_template("login.html")

# =====================================================
# LOGOUT
# =====================================================

@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash("Logged out successfully.", "success")

    return redirect(url_for("login"))
# =====================================================
# USER DASHBOARD
# =====================================================

@app.route("/games/spin", methods=["GET", "POST"])
@login_required
def spin_game():

    entry_fee = 35

    if request.method == "POST":

        wallet = request.form.get("wallet")

        if wallet not in ("task", "referral"):
            flash("Please select a valid wallet.", "danger")
            return redirect(url_for("spin_game"))

        if wallet == "task":
            balance = float(current_user.task_balance or 0)
        else:
            balance = float(current_user.referral_balance or 0)

        if balance < entry_fee:
            flash(
                f"Insufficient balance. You need ₦{entry_fee:,.0f} in the selected wallet.",
                "danger"
            )
            return redirect(url_for("spin_game"))

        # Fixed, disclosed prize distribution
        prizes = [
            (10, 40),
            (20, 25),
            (30, 15),
            (50, 12),
            (100, 8)
        ]

        import random

        prize = random.choices(
            [p[0] for p in prizes],
            weights=[p[1] for p in prizes],
            k=1
        )[0]

        # Deduct entry fee from selected wallet
        if wallet == "task":
            current_user.task_balance = balance - entry_fee
            current_user.task_balance += prize
            wallet_name = "Task Earnings"
        else:
            current_user.referral_balance = balance - entry_fee
            current_user.referral_balance += prize
            wallet_name = "Referral Earnings"

        # Record entry
        add_transaction(
            user_id=current_user.id,
            transaction_type="Spin Entry",
            wallet=wallet_name,
            amount=-entry_fee,
            description="Spin & Win entry fee"
        )

        # Record prize
        add_transaction(
            user_id=current_user.id,
            transaction_type="Spin Prize",
            wallet=wallet_name,
            amount=prize,
            description=f"Spin & Win prize: ₦{prize:,.0f}"
        )

        db.session.commit()

        flash(
            f"🎉 You won ₦{prize:,.0f}!",
            "success"
        )

        return redirect(url_for("spin_game"))

    return render_template(
        "spin.html",
        entry_fee=entry_fee
    )

@app.route("/games/scratch")
@login_required
def scratch_game():
    return render_template("scratch.html")

@app.route("/games")
@login_required
def games():
    return render_template("games.html")

@app.route("/airtime", methods=["GET", "POST"])
@login_required
def airtime():

    if request.method == "POST":

        network = request.form.get("network", "").strip()
        phone = request.form.get("phone", "").strip()
        wallet = request.form.get("wallet", "").strip()

        try:
            amount = float(request.form.get("amount", 0))
        except (TypeError, ValueError):
            amount = 0

        if network not in ("MTN", "Airtel", "Glo", "9mobile"):
            flash("Please select a valid network.", "danger")
            return redirect(url_for("airtime"))

        if not phone.isdigit() or len(phone) != 11:
            flash("Please enter a valid 11-digit phone number.", "danger")
            return redirect(url_for("airtime"))

        if amount < 100:
            flash("Minimum airtime purchase is ₦100.", "danger")
            return redirect(url_for("airtime"))

        if wallet not in ("deposit", "task", "referral"):
            flash("Please select a valid payment wallet.", "danger")
            return redirect(url_for("airtime"))

        # Only completed/approved purchases count toward the fee rule.
        successful_purchases = AirtimePurchase.query.filter(
            AirtimePurchase.user_id == current_user.id,
            AirtimePurchase.status.in_(["Successful", "Approved"])
        ).count()

        if successful_purchases == 0:
            service_fee = 0
        else:
            import math
            service_fee = math.ceil(amount / 100) * 10

        total_amount = amount + service_fee

        # Check the selected wallet before creating the request.
        if wallet == "deposit":
            available_balance = float(current_user.deposit_balance or 0)
        elif wallet == "task":
            available_balance = float(current_user.task_balance or 0)
        else:
            available_balance = float(current_user.referral_balance or 0)

        if available_balance < total_amount:
            flash(
                f"❌ Insufficient balance. Your selected wallet has "
                f"₦{available_balance:,.2f}, but you need "
                f"₦{total_amount:,.2f}.",
                "danger"
            )
            return redirect(url_for("airtime"))

        purchase = AirtimePurchase(
            user_id=current_user.id,
            phone=phone,
            network=network,
            amount=amount,
            service_fee=service_fee,
            total_amount=total_amount,
            wallet=wallet,
            status="Pending"
        )

        db.session.add(purchase)
        db.session.commit()

        flash(
            "Airtime request submitted successfully. Status: Pending.",
            "success"
        )

        return redirect(url_for("airtime"))

    airtime_history = AirtimePurchase.query.filter_by(
        user_id=current_user.id
    ).order_by(
        AirtimePurchase.created_at.desc()
    ).all()

    return render_template(
        "airtime.html",
        airtime_history=airtime_history
    )

@app.route("/dashboard")
@login_required
def dashboard():

    total_tasks = Task.query.filter_by(
        creator_id=current_user.id
    ).count()

    active_tasks = Task.query.filter_by(
        creator_id=current_user.id,
        status="Active"
    ).count()

    completed_tasks = Task.query.filter_by(
        creator_id=current_user.id,
        status="Completed"
    ).count()

    pending_deposits = Deposit.query.filter_by(
        user_id=current_user.id,
        status="Pending"
    ).count()

    pending_withdrawals = Withdrawal.query.filter_by(
        user_id=current_user.id,
        status="Pending"
    ).count()

    pending_submissions = TaskSubmission.query.filter_by(
        worker_id=current_user.id,
        status="Pending"
    ).count()

    return render_template(
        "dashboard.html",
        total_tasks=total_tasks,
        active_tasks=active_tasks,
        completed_tasks=completed_tasks,
        pending_deposits=pending_deposits,
        pending_withdrawals=pending_withdrawals,
        pending_submissions=pending_submissions
    )
@app.route("/transactions")
@login_required
def transactions():

    transactions = Transaction.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Transaction.created_at.desc()
    ).all()

    return render_template(
        "transactions.html",
        transactions=transactions
    )
# =====================================================
# PROFILE
# =====================================================

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    if request.method == "POST":

        profile_picture = request.files.get("profile_picture")

        if profile_picture and profile_picture.filename:

            filename = save_image(
                profile_picture,
                PROFILE_FOLDER
            )

            if filename is None:
                flash("Invalid profile picture format.", "danger")
                return redirect(url_for("profile"))

            current_user.profile_picture = filename

            db.session.commit()

            flash("Profile picture updated successfully.", "success")
            return redirect(url_for("profile"))

        flash("Please select a profile picture.", "warning")
        return redirect(url_for("profile"))

    return render_template("profile.html")


# =====================================================
# ACTIVATE ACCOUNT
# =====================================================

@app.route("/activate", methods=["GET", "POST"])
@login_required
def activate():

    if current_user.is_active_account:
        flash("Your account is already activated.", "info")
        return redirect(url_for("dashboard"))

    settings = WebsiteSettings.query.first()
    activation_fee = settings.activation_fee if settings else 300

    if request.method == "POST":
        try:
            # Make sure the activation fee is valid
            activation_fee = float(activation_fee)

            # Check the CURRENT logged-in user's balance
            if (current_user.deposit_balance or 0) < activation_fee:
                flash(
                    f"Insufficient Deposit Balance. You need ₦{activation_fee:,.0f} to activate your account.",
                    "danger"
                )
                return redirect(url_for("activate"))

            # Deduct activation fee
            current_user.deposit_balance = (
                float(current_user.deposit_balance) - activation_fee
            )

            # Activate CURRENT logged-in user
            current_user.is_active_account = True

            # Add ₦100 activation bonus to Task Earnings
            activation_bonus = 100
            current_user.task_balance = (
                float(current_user.task_balance or 0) + activation_bonus
            )

            # Record activation bonus transaction
            add_transaction(
                user_id=current_user.id,
                transaction_type="Activation Bonus",
                wallet="Task Earnings",
                amount=activation_bonus,
                description="₦100 activation bonus"
            )

            # Record transaction
            add_transaction(
                user_id=current_user.id,
                transaction_type="Account Activation",
                wallet="Deposit Wallet",
                amount=-activation_fee,
                description="Account activation fee"
            )

            # Add notification
            add_notification(
                user_id=current_user.id,
                title="Account Activated",
                message=(
                    f"Your account has been activated successfully. "
                    f"₦{activation_fee:,.0f} was deducted from your Deposit Balance. "
                    f"₦100 activation bonus was added to your Task Earnings."
                )
            )

            # Save everything together
            db.session.commit()

            flash(
                f"Account activated successfully! "
                f"₦{activation_fee:,.0f} has been deducted from your Deposit Balance "
                f"and ₦100 has been added to your Task Earnings.",
                "success"
            )

            return redirect(url_for("dashboard"))

        except Exception as e:
            db.session.rollback()
            print("ACTIVATION ERROR:", repr(e))
            app.logger.exception("ACTIVATION ERROR")

            flash(
                "Activation failed. Please try again.",
                "danger"
            )
            return redirect(url_for("activate"))

    return render_template(
        "activate.html",
        activation_fee=activation_fee
    )

@app.route("/uploads/deposits/<path:filename>")
@login_required
def serve_deposit_screenshot(filename):
    return send_from_directory(
        DEPOSIT_FOLDER,
        filename
    )

# =====================================================
# DEPOSIT
# =====================================================

@app.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit():

    if request.method == "POST":

        amount = request.form.get("amount", type=float)

        payment_account_name = request.form.get(
            "payment_account_name", ""
        ).strip()

        payment_bank_name = request.form.get(
            "payment_bank_name", ""
        ).strip()

        screenshot = request.files.get("screenshot")

        if amount is None or amount < 200:
            flash("Minimum deposit is ₦200.", "danger")
            return redirect(url_for("deposit"))

        if not payment_account_name:
            flash("Please enter the account name used for payment.", "danger")
            return redirect(url_for("deposit"))

        if not payment_bank_name:
            flash("Please enter the bank/payment service used.", "danger")
            return redirect(url_for("deposit"))

        if screenshot is None or screenshot.filename == "":
            flash("Please upload your payment screenshot.", "danger")
            return redirect(url_for("deposit"))

        filename = save_image(
            screenshot,
            DEPOSIT_FOLDER
        )

        if filename is None:
            flash("Invalid screenshot format.", "danger")
            return redirect(url_for("deposit"))

        new_deposit = Deposit(
            user_id=current_user.id,
            amount=amount,
            payment_account_name=payment_account_name,
            payment_bank_name=payment_bank_name,
            screenshot=filename,
            status="Pending"
        )

        db.session.add(new_deposit)

        db.session.commit()

        flash(
            "Deposit submitted successfully. Wait for admin approval.",
            "success"
        )

        return redirect(url_for("dashboard"))

    deposits = Deposit.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Deposit.created_at.desc()
    ).all()

    settings = WebsiteSettings.query.first()
    return render_template(
        "deposit.html",
        deposits=deposits,
        settings=settings
    )

# =====================================================
# CREATE TASK
# =====================================================

@app.route("/create_task", methods=["GET", "POST"])
@login_required
def create_task():

    TASK_PRICES = {
        "Telegram Bot": (35, 25),
        "WhatsApp Group / Telegram": (7, 7),
        "Custom Task": (50, 40),
        "App Install and Register": (45, 45),
        "YouTube Subscribers": (10, 10),
        "Facebook Followers": (7, 7),
        "Website Signups": (25, 10),
        "Instagram Followers": (7, 6),
        "TikTok Followers": (7, 6),
        "Facebook, TikTok, Instagram and YouTube Likes": (5, 5),
        "Facebook, TikTok, Instagram and YouTube Comments": (6, 7)
    }

    if request.method == "POST":

        task_type = request.form.get("task_type")
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        task_link = request.form.get("task_link", "").strip()

        workers_needed = request.form.get(
            "workers_needed",
            type=int
        )

        if task_type not in TASK_PRICES:
            flash("Invalid task type.", "danger")
            return redirect(url_for("create_task"))

        if workers_needed is None or workers_needed < 5:
            flash(
                "Minimum workers is 5.",
                "danger"
            )
            return redirect(url_for("create_task"))

        worker_reward, website_fee = TASK_PRICES[task_type]

        total_cost = (
            worker_reward + website_fee
        ) * workers_needed

        if current_user.deposit_balance < total_cost:
            flash(
                "Insufficient funds. Please deposit first.",
                "danger"
            )
            return redirect(url_for("create_task"))

        current_user.deposit_balance -= total_cost

        task = Task(
            creator_id=current_user.id,
            task_type=task_type,
            title=title,
            description=description,
            task_link=task_link,
            worker_reward=worker_reward,
            website_fee=website_fee,
            total_cost=total_cost,
            workers_needed=workers_needed,
            status="Active"
        )

        db.session.add(task)

        current_user.total_tasks_created += 1

        db.session.commit()

        flash(
            "Task created successfully.",
            "success"
        )

        return redirect(url_for("my_tasks"))

    return render_template(
        "create_task.html"
    )
# =====================================================
# TASK ROUTES
# =====================================================

@app.route("/tasks")
@login_required
def tasks():

    if not current_user.is_active_account:
        flash(
            "Activate your account before performing tasks.",
            "warning"
        )
        return redirect(url_for("activate"))

    submitted_task_ids = db.session.query(
        TaskSubmission.task_id
    ).filter_by(
        worker_id=current_user.id
    ).subquery()

    tasks = Task.query.filter(
        Task.status == "Active",
        Task.creator_id != current_user.id,
        Task.workers_completed < Task.workers_needed,
        ~Task.id.in_(submitted_task_ids)
    ).order_by(
        Task.created_at.desc()
    ).all()

    return render_template(
        "tasks.html",
        tasks=tasks
    )


@app.route("/task/<int:task_id>")
@login_required
def task_details(task_id):

    if not current_user.is_active_account:
        flash(
            "Activate your account before performing tasks.",
            "warning"
        )
        return redirect(url_for("activate"))

    task = Task.query.get_or_404(task_id)

    return render_template(
        "task_details.html",
        task=task
    )


@app.route("/submit_proof/<int:task_id>", methods=["GET", "POST"])
@login_required
def submit_proof(task_id):

    task = Task.query.get_or_404(task_id)

    if task.creator_id == current_user.id:
        flash("You cannot complete your own task.", "danger")
        return redirect(url_for("tasks"))

    if task.status != "Active":
        flash("This task is no longer available.", "danger")
        return redirect(url_for("tasks"))

    if task.workers_completed >= task.workers_needed:
        flash("This task is already full.", "warning")
        return redirect(url_for("tasks"))

    existing = TaskSubmission.query.filter_by(
        task_id=task.id,
        worker_id=current_user.id
    ).first()

    if existing:
        flash("You have already submitted this task.", "warning")
        return redirect(url_for("tasks"))

    if request.method == "POST":

        username = request.form.get("task_username", "").strip()
        note = request.form.get("note", "").strip()

        screenshot = request.files.get("screenshot")

        if screenshot is None or screenshot.filename == "":
            flash("Please upload your proof screenshot.", "danger")
            return redirect(url_for("submit_proof", task_id=task.id))

        filename = save_image(
            screenshot,
            TASK_SUBMISSION_FOLDER
        )

        if filename is None:
            flash("Invalid screenshot format.", "danger")
            return redirect(url_for("submit_proof", task_id=task.id))

        submission = TaskSubmission(
            task_id=task.id,
            worker_id=current_user.id,
            task_username=username,
            screenshot=filename,
            note=note,
            status="Pending"
        )

        db.session.add(submission)
        db.session.commit()

        flash("Task submitted successfully.", "success")

        return redirect(url_for("my_submissions"))

    return render_template(
        "submit_proof.html",
        task=task
    )

@app.route("/my_tasks")
@login_required
def my_tasks():

    tasks = Task.query.filter_by(
        creator_id=current_user.id
    ).order_by(
        Task.created_at.desc()
    ).all()

    return render_template(
        "my_tasks.html",
        tasks=tasks
    )


@app.route("/my_submissions")
@login_required
def my_submissions():

    submissions = TaskSubmission.query.filter_by(
        worker_id=current_user.id
    ).order_by(
        TaskSubmission.submitted_at.desc()
    ).all()

    return render_template(
        "my_submissions.html",
        submissions=submissions
    )
@app.route("/task/<int:task_id>/submissions")
@login_required
def task_submissions(task_id):

    task = Task.query.get_or_404(task_id)

    if task.creator_id != current_user.id:
        abort(403)

    submissions = TaskSubmission.query.filter_by(
        task_id=task.id
    ).order_by(
        TaskSubmission.submitted_at.desc()
    ).all()

    return render_template(
        "task_submissions.html",
        task=task,
        submissions=submissions
    )


@app.route("/submission/<int:submission_id>/approve")
@login_required
def approve_submission(submission_id):

    submission = TaskSubmission.query.get_or_404(submission_id)

    if submission.task.creator_id != current_user.id:
        abort(403)

    if submission.status != "Pending":
        flash("This submission has already been reviewed.", "warning")
        return redirect(
            url_for(
                "task_submissions",
                task_id=submission.task.id
            )
        )

    submission.status = "Approved"

    submission.reviewed_at = datetime.utcnow()

    submission.worker.task_balance += submission.task.worker_reward

    submission.worker.total_tasks_completed += 1

    submission.task.workers_completed += 1

    if submission.task.workers_completed >= submission.task.workers_needed:
        submission.task.status = "Completed"

    db.session.commit()

    flash("Submission approved successfully.", "success")

    return redirect(
        url_for(
            "task_submissions",
            task_id=submission.task.id
        )
    )
@app.route("/submission/<int:submission_id>/reject", methods=["GET", "POST"])
@login_required
def reject_submission(submission_id):

    submission = TaskSubmission.query.get_or_404(submission_id)

    if submission.task.creator_id != current_user.id:
        abort(403)

    if submission.status != "Pending":
        flash("This submission has already been reviewed.", "warning")
        return redirect(
            url_for(
                "task_submissions",
                task_id=submission.task.id
            )
        )

    if request.method == "POST":

        reason = request.form.get("reason", "").strip()

        if not reason:
            flash("Please provide a rejection reason.", "danger")
            return redirect(
                url_for(
                    "reject_submission",
                    submission_id=submission.id
                )
            )

        submission.status = "Rejected"
        submission.rejection_reason = reason
        submission.reviewed_at = datetime.utcnow()

        db.session.commit()

        flash("Submission rejected.", "success")
        return redirect(
            url_for(
                "task_submissions",
                task_id=submission.task.id
            )
        )

    return render_template(
        "reject_submission.html",
        submission=submission
    )

# =====================================================
# WITHDRAWAL & REFERRALS
# =====================================================

@app.route("/withdraw", methods=["GET", "POST"])
@login_required
def withdraw():

    if request.method == "POST":

        wallet = request.form.get("wallet")

        amount = request.form.get(
            "amount",
            type=float
        )

        bank = request.form.get("bank", "").strip()

        account_name = request.form.get(
            "account_name",
            ""
        ).strip()

        account_number = request.form.get(
            "account_number",
            ""
        ).strip()

        if wallet == "Task":

            if amount < 350 or amount > 3000:

                flash(
                    "Task wallet withdrawal must be between ₦350 and ₦3,000.",
                    "danger"
                )

                return redirect(url_for("withdraw"))

            if current_user.task_balance < amount:

                flash(
                    "Insufficient Task Earnings Balance.",
                    "danger"
                )

                return redirect(url_for("withdraw"))

        elif wallet == "Referral":

            if amount < 300 or amount > 5000:

                flash(
                    "Referral wallet withdrawal must be between ₦300 and ₦5,000.",
                    "danger"
                )

                return redirect(url_for("withdraw"))

            if current_user.referral_balance < amount:

                flash(
                    "Insufficient Referral Earnings Balance.",
                    "danger"
                )

                return redirect(url_for("withdraw"))

        else:

            flash("Invalid wallet selected.", "danger")

            return redirect(url_for("withdraw"))

        withdrawal = Withdrawal(
            user_id=current_user.id,
            wallet=wallet,
            amount=amount,
            bank=bank,
            account_name=account_name,
            account_number=account_number,
            status="Pending"
        )

        db.session.add(withdrawal)

        db.session.commit()
        add_notification(
            user_id=user.id,
            title="Withdrawal Approved",
            message=f"Your withdrawal request of ₦{withdrawal.amount:.2f} from your {withdrawal.wallet} Wallet has been approved."
        )
        flash(
            "Withdrawal request submitted successfully.",
            "success"
        )

        return redirect(url_for("dashboard"))

    withdrawals = Withdrawal.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Withdrawal.created_at.desc()
    ).all()

    return render_template(
        "withdraw.html",
        withdrawals=withdrawals
    )

@app.route("/referrals")
@login_required
def referrals():

    return render_template("referrals.html")


# =====================================================
# ADMIN LOGIN
# =====================================================

@app.route("/admin", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()

        password = request.form.get("password", "")

        user = User.query.filter_by(
            email=email
        ).first()

        if user and user.is_admin and user.check_password(password):

            login_user(user)

            flash(
                "Admin login successful!",
                "success"
            )

            return redirect(
                url_for("admin_dashboard")
            )

        flash(
            "Invalid admin Gmail or password.",
            "danger"
        )

    return render_template("admin_login.html")

# =====================================================
# ADMIN DASHBOARD
# =====================================================


@app.route("/admin/activation/<int:activation_id>/approve")
@login_required
def approve_activation(activation_id):

    if not current_user.is_admin:
        abort(403)

    activation = Activation.query.get_or_404(activation_id)

    activation.status = "Approved"

    activation.reviewed_by = current_user.id

    activation.user.is_active_account = True

    db.session.commit()

    # ==========================================
    # REFERRAL REWARD
    # ==========================================

    user = activation.user

    if user.referred_by:

        referrer = User.query.filter_by(
            referral_code=user.referred_by
        ).first()

        if referrer:

            already_paid = Transaction.query.filter_by(
                user_id=referrer.id,
                transaction_type="Referral Reward",
                description=f"Referral reward for {user.username}"
            ).first()

            if already_paid is None:

                referrer.referral_balance += 100

                add_notification(
                    user_id=referrer.id,
                    title="Referral Reward Received",
                    message=f"You received ₦100 because {user.username} activated their account using your referral code."
                )

                add_transaction(
                    user_id=referrer.id,
                    transaction_type="Referral Reward",
                    wallet="Referral Wallet",
                    amount=100,
                    description=f"Referral reward for {user.username}"
                )

    db.session.commit()

    flash("Activation approved successfully.", "success")

    return redirect(url_for("admin_activations"))
# =====================================================
# ADMIN PAGES
# =====================================================

@app.route("/admin_dashboard")
@login_required
def admin_dashboard():

    if not current_user.is_admin:
        abort(403)

    return render_template("admin_dashboard.html")


@app.route("/admin_users")
@login_required
def admin_users():

    if not current_user.is_admin:
        abort(403)

    return render_template("admin_users.html")

@app.route("/admin/deposits")
@login_required
def admin_deposits():

    if not current_user.is_admin:
        abort(403)

    deposits = Deposit.query.order_by(
        Deposit.created_at.desc()
    ).all()

    return render_template(
        "admin_deposits.html",
        deposits=deposits
    )


@app.route("/admin/deposit/<int:deposit_id>/approve")
@login_required
def approve_deposit(deposit_id):

    if not current_user.is_admin:
        abort(403)

    deposit = Deposit.query.get_or_404(deposit_id)

    if deposit.status == "Approved":
        flash("This deposit has already been approved.", "warning")
        return redirect(url_for("admin_deposits"))

    deposit.approve()

    db.session.commit()
    add_notification(
        user_id=deposit.user_id,
        title="Deposit Approved",
        message=f"Your deposit of ₦{deposit.amount:.2f} has been approved and added to your Deposit Wallet."
    )
    flash("Deposit approved successfully.", "success")

    return redirect(url_for("admin_deposits"))
@app.route("/admin/deposit/<int:deposit_id>/reject", methods=["GET", "POST"])
@login_required
def reject_deposit(deposit_id):

    if not current_user.is_admin:
        abort(403)

    deposit = Deposit.query.get_or_404(deposit_id)

    if deposit.status != "Pending":
        flash("This deposit has already been processed.", "warning")
        return redirect(url_for("admin_deposits"))

    if request.method == "POST":

        reason = request.form.get("reason", "").strip()

        if not reason:
            flash("Rejection reason is required.", "danger")
            return redirect(url_for("reject_deposit", deposit_id=deposit.id))

        deposit.reject(reason)

        db.session.commit()

        flash("Deposit rejected successfully.", "success")

        return redirect(url_for("admin_deposits"))

    return render_template(
        "reject_deposit.html",
        deposit=deposit
    )


@app.route("/admin_submissions")
@login_required
def admin_submissions():

    if not current_user.is_admin:
        abort(403)

    submissions = TaskSubmission.query.order_by(
        TaskSubmission.created_at.desc()
    ).all()

    return render_template(
        "admin_submissions.html",
        submissions=submissions
    )


@app.route("/admin/withdrawals")
@login_required
def admin_withdrawals():

    if not current_user.is_admin:
        abort(403)

    withdrawals = Withdrawal.query.order_by(
        Withdrawal.created_at.desc()
    ).all()

    return render_template(
        "admin_withdrawals.html",
        withdrawals=withdrawals
    )

@app.route("/admin/airtime")
@login_required
def admin_airtime():

    if not current_user.is_admin:
        abort(403)

    purchases = AirtimePurchase.query.order_by(
        AirtimePurchase.created_at.desc()
    ).all()

    return render_template(
        "admin_airtime.html",
        purchases=purchases
    )


@app.route("/admin/airtime/<int:purchase_id>/approve")
@login_required
def approve_airtime(purchase_id):

    if not current_user.is_admin:
        abort(403)

    purchase = AirtimePurchase.query.get_or_404(purchase_id)

    if purchase.status != "Pending":
        flash("This airtime request has already been processed.", "warning")
        return redirect(url_for("admin_airtime"))

    user = purchase.user
    total = float(purchase.total_amount or purchase.amount)

    if purchase.wallet == "deposit":
        balance = float(user.deposit_balance or 0)

        if balance < total:
            flash("User has insufficient Deposit Balance.", "danger")
            return redirect(url_for("admin_airtime"))

        user.deposit_balance = balance - total
        wallet_name = "Deposit Wallet"

    elif purchase.wallet == "task":
        balance = float(user.task_balance or 0)

        if balance < total:
            flash("User has insufficient Task Earnings balance.", "danger")
            return redirect(url_for("admin_airtime"))

        user.task_balance = balance - total
        wallet_name = "Task Earnings"

    elif purchase.wallet == "referral":
        balance = float(user.referral_balance or 0)

        if balance < total:
            flash("User has insufficient Referral Earnings balance.", "danger")
            return redirect(url_for("admin_airtime"))

        user.referral_balance = balance - total
        wallet_name = "Referral Earnings"

    else:
        flash("Invalid payment wallet.", "danger")
        return redirect(url_for("admin_airtime"))

    purchase.status = "Approved"
    purchase.approved_at = datetime.utcnow()

    add_transaction(
        user_id=user.id,
        transaction_type="Airtime Purchase",
        wallet=wallet_name,
        amount=-total,
        description=(
            f"{purchase.network} airtime ₦{purchase.amount:,.2f} "
            f"for {purchase.phone}; service fee ₦{purchase.service_fee or 0:,.2f}"
        )
    )

    db.session.commit()

    add_notification(
        user_id=user.id,
        title="Airtime Purchase Approved",
        message=(
            f"Your {purchase.network} airtime request of "
            f"₦{purchase.amount:,.2f} was approved. "
            f"Total charged: ₦{total:,.2f}."
        )
    )

    flash("Airtime purchase approved successfully.", "success")
    return redirect(url_for("admin_airtime"))


@app.route("/admin/airtime/<int:purchase_id>/reject", methods=["GET", "POST"])
@login_required
def reject_airtime(purchase_id):

    if not current_user.is_admin:
        abort(403)

    purchase = AirtimePurchase.query.get_or_404(purchase_id)

    if purchase.status != "Pending":
        flash("This airtime request has already been processed.", "warning")
        return redirect(url_for("admin_airtime"))

    if request.method == "POST":
        reason = request.form.get("reason", "").strip()

        if not reason:
            flash("A rejection reason is required.", "danger")
            return redirect(
                url_for("reject_airtime", purchase_id=purchase.id)
            )

        purchase.status = "Rejected"
        purchase.rejection_reason = reason

        db.session.commit()

        add_notification(
            user_id=purchase.user_id,
            title="Airtime Purchase Rejected",
            message=(
                f"Your {purchase.network} airtime request of "
                f"₦{purchase.amount:,.2f} was rejected.\n\n"
                f"Reason: {reason}"
            )
        )

        flash("Airtime request rejected successfully.", "success")
        return redirect(url_for("admin_airtime"))

    return render_template(
        "reject_airtime.html",
        purchase=purchase
    )


@app.route("/admin/withdrawal/<int:withdrawal_id>/approve")
@login_required
def approve_withdrawal(withdrawal_id):

    if not current_user.is_admin:
        abort(403)

    withdrawal = Withdrawal.query.get_or_404(withdrawal_id)

    if withdrawal.status != "Pending":
        flash(
            "This withdrawal has already been processed.",
            "warning"
        )
        return redirect(url_for("admin_withdrawals"))

    user = withdrawal.user

    if withdrawal.wallet == "Task":

        if user.task_balance < withdrawal.amount:
            flash(
                "User has insufficient Task Wallet balance.",
                "danger"
            )
            return redirect(url_for("admin_withdrawals"))

        user.task_balance -= withdrawal.amount

    elif withdrawal.wallet == "Referral":

        if user.referral_balance < withdrawal.amount:
            flash(
                "User has insufficient Referral Wallet balance.",
                "danger"
            )
            return redirect(url_for("admin_withdrawals"))

        user.referral_balance -= withdrawal.amount

    withdrawal.status = "Approved"

    add_transaction(
        user_id=user.id,
        transaction_type="Withdrawal",
        wallet=f"{withdrawal.wallet} Wallet",
        amount=-withdrawal.amount,
        description="Withdrawal approved"
    )

    db.session.commit()

    flash(
        "Withdrawal approved successfully.",
        "success"
    )

@app.route("/admin/withdrawal/<int:withdrawal_id>/reject", methods=["GET", "POST"])
@login_required
def reject_withdrawal(withdrawal_id):

    if not current_user.is_admin:
        abort(403)

    withdrawal = Withdrawal.query.get_or_404(withdrawal_id)

    if withdrawal.status != "Pending":
        flash(
            "This withdrawal has already been processed.",
            "warning"
        )
        return redirect(url_for("admin_withdrawals"))

    if request.method == "POST":

        reason = request.form.get("reason", "").strip()

        if not reason:
            flash(
                "A rejection reason is required.",
                "danger"
            )
            return redirect(
                url_for(
                    "reject_withdrawal",
                    withdrawal_id=withdrawal.id
                )
            )

        withdrawal.status = "Rejected"
        withdrawal.rejection_reason = reason

        db.session.commit()
        add_notification(
            user_id=withdrawal.user.id,
            title="Withdrawal Rejected",
            message=f"Your withdrawal request of ₦{withdrawal.amount:.2f} was rejected.\n\nReason: {reason}"
        )
        flash(
            "Withdrawal rejected successfully.",
            "success"
        )

        return redirect(url_for("admin_withdrawals"))

    return render_template(
        "reject_withdrawal.html",
        withdrawal=withdrawal
    )
    return redirect(url_for("admin_withdrawals"))
@app.route("/admin_statistics")
@login_required
def admin_statistics():

    if not current_user.is_admin:
        abort(403)

    return render_template("admin_statistics.html")

@app.route("/admin/settings", methods=["GET", "POST"])
@login_required
def admin_settings():

    if not current_user.is_admin:
        abort(403)

    settings = WebsiteSettings.query.first()

    if request.method == "POST":

        settings.website_name = request.form.get("website_name")

        settings.activation_fee = float(
            request.form.get("activation_fee")
        )

        settings.referral_reward = float(
            request.form.get("referral_reward")
        )

        settings.bank_name = request.form.get("bank_name")

        settings.account_name = request.form.get("account_name")

        settings.account_number = request.form.get("account_number")

        settings.task_min_withdraw = float(
            request.form.get("task_min_withdraw")
        )

        settings.task_max_withdraw = float(
            request.form.get("task_max_withdraw")
        )

        settings.referral_min_withdraw = float(
            request.form.get("referral_min_withdraw")
        )

        settings.referral_max_withdraw = float(
            request.form.get("referral_max_withdraw")
        )

        settings.whatsapp_link = request.form.get("whatsapp_link")

        db.session.commit()

        flash(
            "Website settings updated successfully.",
            "success"
        )

        return redirect(url_for("admin_settings"))

    return render_template(
        "admin_settings.html",
        settings=settings
    )

# =====================================================
# RUN APPLICATION
# =====================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )

