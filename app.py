from flask import Flask, render_template, render_template_string, redirect, url_for, request, flash, abort, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
from datetime import datetime, timedelta
import os
from math import radians, cos, sin, asin, sqrt
from dotenv import load_dotenv
from functools import wraps
from itsdangerous import URLSafeTimedSerializer
import secrets

# Import analytics module
from analytics_routes import analytics_bp
from storage import (
    ALLOWED_EXTENSIONS,
    PRIVATE_PREFIX,
    allowed_file,
    get_private_image_signed_url,
    upload_image,
)

# Load environment variables
load_dotenv()

IS_PRODUCTION = (
    os.getenv('FLASK_ENV', '').strip().lower() == 'production'
    or os.getenv('RENDER', '').strip().lower() == 'true'
)

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

secret_key = os.getenv('SECRET_KEY', '').strip()
if not secret_key:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY environment variable must be set in production.")
    secret_key = secrets.token_hex(32)
app.secret_key = secret_key

app.config['GOOGLE_MAPS_API_KEY'] = os.getenv('GOOGLE_MAPS_API_KEY', '')
UPLOAD_FOLDER = 'static/uploads/portfolio'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max upload size

# Secure session & cookie settings
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION
app.config['REMEMBER_COOKIE_HTTPONLY'] = True
app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'
app.config['REMEMBER_COOKIE_SECURE'] = IS_PRODUCTION
if IS_PRODUCTION:
    app.config['PREFERRED_URL_SCHEME'] = 'https'

# Create local upload directories for development fallback
if not IS_PRODUCTION:
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs('static/uploads/problems', exist_ok=True)
    os.makedirs('static/uploads/works', exist_ok=True)

# -------- Context Processors --------
@app.context_processor
def inject_google_maps_key():
    """Make Google Maps API key and image URL resolver available in all templates."""
    def resolve_image_url(stored_value, folder='portfolio'):
        if not stored_value:
            return ''
        if stored_value.startswith('http://') or stored_value.startswith('https://'):
            return stored_value
        return url_for('static', filename=f'uploads/{folder}/{stored_value}')

    return {
        'google_maps_api_key': app.config.get('GOOGLE_MAPS_API_KEY', ''),
        'resolve_image_url': resolve_image_url,
    }

# ---------------- Database ----------------
database_url = os.getenv('DATABASE_URL', '').strip()
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

if not database_url:
    if IS_PRODUCTION:
        raise RuntimeError("DATABASE_URL environment variable must be set in production.")
    os.makedirs(app.instance_path, exist_ok=True)
    database_url = f"sqlite:///{os.path.join(app.instance_path, 'home_services_dev.db')}"

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

engine_options = {'pool_pre_ping': True, 'pool_recycle': 300}
if database_url.startswith('postgresql://') and 'sslmode=' not in database_url:
    if IS_PRODUCTION or 'supabase' in database_url:
        engine_options['connect_args'] = {'sslmode': 'require'}
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = engine_options

db = SQLAlchemy(app)

# ---------------- Login Manager ----------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- Models ----------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=True)
    password = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    address = db.Column(db.Text, nullable=True)
    role = db.Column(db.String(20), nullable=False)  # 'customer' or 'provider'
    services = db.relationship('Service', backref='provider', lazy=True)
    bookings = db.relationship('Booking', foreign_keys='Booking.user_id', backref='customer', lazy=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    email_verified = db.Column(db.Boolean, default=False)
    notifications = db.relationship('Notification', backref='user', lazy=True, cascade='all, delete-orphan')

class ServiceCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    icon = db.Column(db.String(50), default='bi-tools')  # Bootstrap icon
    services = db.relationship('Service', backref='category', lazy=True)

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('service_category.id'), nullable=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    bookings = db.relationship('Booking', backref='service_obj', lazy=True)
    packages = db.relationship('ServicePackage', backref='service', lazy=True, cascade='all, delete-orphan')
    favorites = db.relationship('Favorite', backref='service', lazy=True, cascade='all, delete-orphan')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def packages_data(self):
        return [p.to_dict() for p in self.packages]

class ServicePackage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    tier_name = db.Column(db.String(100), nullable=False)  # Basic, Standard, Premium
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    duration_days = db.Column(db.Integer, default=1)  # Expected completion time
    features = db.Column(db.Text)  # Comma-separated features
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'tier_name': self.tier_name,
            'description': self.description,
            'price': self.price,
            'duration_days': self.duration_days,
            'features': self.features,
        }

class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'service_id', name='unique_user_service'),)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'))
    package_id = db.Column(db.Integer, db.ForeignKey('service_package.id'), nullable=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    status = db.Column(db.String(50), default='Pending')  # Pending, Accepted, In Progress, Completed
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    accepted_at = db.Column(db.DateTime, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    service = db.relationship('Service', foreign_keys=[service_id])
    provider = db.relationship('User', foreign_keys=[provider_id])
    package = db.relationship('ServicePackage', backref='bookings')
    problem_description = db.Column(db.Text)
    problem_image = db.Column(db.Text, nullable=True)
    customer_latitude = db.Column(db.Float, nullable=True)
    customer_longitude = db.Column(db.Float, nullable=True)
    review = db.relationship('Review', uselist=False, backref='booking')
class Portfolio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(150))
    image_filename = db.Column(db.Text)
    description = db.Column(db.Text)

    provider = db.relationship('User', backref='portfolio')
class Rating(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    rating = db.Column(db.Integer)  # 1 to 5
    review = db.Column(db.Text)

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'))
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    rating = db.Column(db.Integer)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ProviderWork(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    image = db.Column(db.Text)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    provider = db.relationship('User', backref='works')


class EmailVerificationToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    token = db.Column(db.String(200), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(hours=24))


class PasswordResetToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    token = db.Column(db.String(200), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(hours=1))


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), default='info')  # info, success, warning, danger
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    link = db.Column(db.String(200), nullable=True)



with app.app_context():
    db.create_all()

# ---------------- Routes ----------------

# Home
@app.route('/')
def home():
    return render_template('index.html')

# Signup
@app.route('/signup', methods=['GET','POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role')

        # Validation
        if not username or not email or not password or not confirm_password or not role:
            flash("All fields are required!", "danger")
            return redirect(url_for('signup'))

        if role not in ('customer', 'provider'):
            flash("Invalid role selected!", "danger")
            return redirect(url_for('signup'))
        
        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for('signup'))
        
        if len(password) < 6:
            flash("Password must be at least 6 characters!", "danger")
            return redirect(url_for('signup'))

        if User.query.filter_by(username=username).first():
            flash("Username already exists!", "danger")
            return redirect(url_for('signup'))
        
        if User.query.filter_by(email=email).first():
            flash("Email already registered!", "danger")
            return redirect(url_for('signup'))

        hashed_password = generate_password_hash(password, method="pbkdf2:sha256", salt_length=8)

        new_user = User(username=username, email=email, password=hashed_password, role=role, email_verified=False)
        db.session.add(new_user)
        db.session.commit()
        
        # Create verification token
        token = generate_token()
        verification = EmailVerificationToken(user_id=new_user.id, token=token)
        db.session.add(verification)
        db.session.commit()
        
        flash("Signup successful! Check your email to verify your account.", "info")
        return redirect(url_for('login'))

    return render_template('signup.html')

# Login
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()
        if not user or not check_password_hash(user.password, password):
            flash("Invalid credentials!", "danger")
            return redirect(url_for('login'))

        login_user(user)
        flash("Logged in successfully!", "success")
        if user.role == 'provider':
            return redirect(url_for('provider_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))

    return render_template('login.html')

# Edit Profile
@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        email = request.form.get('email')
        phone = request.form.get('phone')
        address = request.form.get('address')
        
        # Validate email uniqueness if changed
        if email and email != current_user.email:
            if User.query.filter_by(email=email).first():
                flash("Email already in use!", "danger")
                return redirect(url_for('edit_profile'))
        
        current_user.email = email
        current_user.phone = phone
        current_user.address = address
        db.session.commit()
        
        flash("Profile updated successfully!", "success")
        if current_user.role == 'provider':
            return redirect(url_for('provider_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
    
    return render_template('edit_profile.html')

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out successfully!", "success")
    return redirect(url_for('login'))

# Customer Dashboard
@app.route('/user_dashboard')
@login_required
def user_dashboard():
    if current_user.role != 'customer':
        flash("Access denied!", "danger")
        return redirect(url_for('provider_dashboard'))

    bookings = Booking.query.filter_by(user_id=current_user.id).all()
    profile_completion = get_profile_completion(current_user)
    unread_notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    
    return render_template('user_dashboard.html', bookings=bookings, 
                         profile_completion=profile_completion,
                         unread_notifications=unread_notifications)

# Provider Dashboard
@app.route('/provider_dashboard', methods=['GET','POST'])
@login_required
def provider_dashboard():
    if current_user.role != 'provider':
        flash("Access denied!", "danger")
        return redirect(url_for('user_dashboard'))

    if request.method == 'POST':
        booking_id = request.form.get('booking_id')
        new_status = request.form.get('status')
        booking = Booking.query.get(booking_id)
        if booking and booking.provider_id == current_user.id:
            booking.status = new_status
            
            # Update timeline timestamps
            if new_status == 'Accepted' and not booking.accepted_at:
                booking.accepted_at = datetime.utcnow()
            elif new_status == 'In Progress' and not booking.started_at:
                booking.started_at = datetime.utcnow()
            elif new_status == 'Completed' and not booking.completed_at:
                booking.completed_at = datetime.utcnow()
            
            db.session.commit()
            
            # Notify customer
            create_notification(
                booking.user_id,
                "Booking Status Update",
                f"Your booking status has been updated to {new_status}",
                "info",
                url_for('user_dashboard')
            )
            
            flash(f"Booking {booking_id} updated to {new_status}", "success")
        else:
            flash("Invalid booking!", "danger")
        return redirect(url_for('provider_dashboard'))

    bookings = Booking.query.filter_by(provider_id=current_user.id).all()
    services = Service.query.filter_by(provider_id=current_user.id).all()
    profile_completion = get_profile_completion(current_user)
    unread_notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    
    return render_template('provider_dashboard.html', bookings=bookings, services=services,
                         profile_completion=profile_completion,
                         unread_notifications=unread_notifications)

# Add Service (Provider)
@app.route('/add_service', methods=['GET','POST'])
@login_required
def add_service():
    if current_user.role != 'provider':
        flash("Only service providers can add services!", "danger")
        return redirect(url_for('user_dashboard'))

    categories = ServiceCategory.query.all()

    if request.method == 'POST':
        service_name = request.form.get('service_name')
        description = request.form.get('description', '')
        category_id = request.form.get('category_id', type=int)
        price = request.form.get('price', type=float)
        
        new_service = Service(
            name=service_name,
            description=description,
            category_id=category_id,
            price=price,
            provider_id=current_user.id
        )
        db.session.add(new_service)
        db.session.commit()
        
        # Add packages if provided
        for i in range(1, 4):  # Up to 3 packages
            tier_name = request.form.get(f'tier_name_{i}')
            if tier_name:
                package_price = request.form.get(f'tier_price_{i}', type=float)
                package_desc = request.form.get(f'tier_description_{i}', '')
                
                package = ServicePackage(
                    service_id=new_service.id,
                    tier_name=tier_name,
                    description=package_desc,
                    price=package_price or price
                )
                db.session.add(package)
        
        db.session.commit()
        flash(f"Service '{service_name}' added successfully!", "success")
        return redirect(url_for('provider_dashboard'))

    return render_template('add_service.html', categories=categories)

@app.route('/upload_portfolio', methods=['GET', 'POST'])
@login_required
def upload_portfolio():
    if current_user.role != 'provider':
        flash("Only providers can upload portfolio!", "danger")
        return redirect(url_for('user_dashboard'))

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        file = request.files.get('image')

        try:
            stored_ref = upload_image(
                file,
                category='portfolio',
                owner_id=current_user.id,
                is_private=False,
            )
        except (ValueError, RuntimeError) as exc:
            flash(str(exc), "danger")
            return redirect(url_for('upload_portfolio'))

        new_portfolio = Portfolio(
            provider_id=current_user.id,
            title=title,
            description=description,
            image_filename=stored_ref
        )
        db.session.add(new_portfolio)
        db.session.commit()
        flash("Portfolio uploaded successfully!", "success")
        return redirect(url_for('provider_dashboard'))

    return render_template('upload_portfolio.html')

# Book Service (Customer)
@app.route('/book_service', methods=['GET','POST'])
@login_required
def book_service():
    if current_user.role != 'customer':
        flash("Only customers can book services!", "danger")
        return redirect(url_for('provider_dashboard'))

    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    category_id = request.args.get('category', type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    sort = request.args.get('sort', 'latest')
    
    # Get all categories for filter
    categories = ServiceCategory.query.all()
    
    query = Service.query

    # Filter by category
    if category_id:
        query = query.filter(Service.category_id == category_id)

    # Search by service name
    if search:
        query = query.filter(Service.name.ilike(f"%{search}%"))

    # Price filtering
    if min_price is not None:
        query = query.filter(Service.price >= min_price)
    if max_price is not None:
        query = query.filter(Service.price <= max_price)

    # Sorting
    if sort == 'popular':
        query = query.outerjoin(Booking).group_by(Service.id).order_by(db.func.count(Booking.id).desc())
    elif sort == 'rating':
        query = query.outerjoin(Booking).outerjoin(Review).group_by(Service.id).order_by(db.func.avg(Review.rating).desc())
    else:  # latest
        query = query.order_by(Service.created_at.desc())

    # Pagination
    paginated = query.paginate(page=page, per_page=10, error_out=False)
    services = paginated.items

    if request.method == 'POST':
        service_id = request.form.get('service_id')
        package_id = request.form.get('package_id')
        problem_description = request.form.get('problem_description')
        
        try:
            lat_str = request.form.get('latitude', '').strip()
            lon_str = request.form.get('longitude', '').strip()
            lat = float(lat_str) if lat_str else 0.0
            lon = float(lon_str) if lon_str else 0.0
        except (ValueError, TypeError):
            lat = 0.0
            lon = 0.0
        
        service = Service.query.get(service_id)
        if not service:
            flash("Service not found!", "danger")
            return redirect(url_for('book_service'))
        
        filename = None
        file = request.files.get('problem_image')
        if file and file.filename:
            try:
                filename = upload_image(
                    file,
                    category='problems',
                    owner_id=current_user.id,
                    is_private=True,
                )
            except (ValueError, RuntimeError) as exc:
                flash(str(exc), "danger")
                return redirect(url_for('book_service'))
        
        new_booking = Booking(
            user_id=current_user.id,
            service_id=service.id,
            package_id=package_id if package_id else None,
            provider_id=service.provider_id,
            problem_description=problem_description,
            problem_image=filename,
            customer_latitude=lat,
            customer_longitude=lon,
            status='Pending'
        )
        db.session.add(new_booking)
        db.session.commit()
        
        create_notification(
            service.provider_id,
            "New Booking",
            f"New booking for {service.name}",
            "info",
            url_for('provider_dashboard')
        )
        
        flash(f"Service '{service.name}' booked successfully!", "success")
        return redirect(url_for('user_dashboard'))

    return render_template('book_service.html', services=services, categories=categories, search=search, 
                         category_id=category_id, min_price=min_price, max_price=max_price, sort=sort, 
                         paginated=paginated)
@app.route('/upload_work', methods=['GET', 'POST'])
@login_required
def upload_work():
    if current_user.role != 'provider':
        abort(403)

    if request.method == 'POST':
        image = request.files.get('image')
        description = request.form.get('description', '')

        try:
            stored_ref = upload_image(
                image,
                category='works',
                owner_id=current_user.id,
                is_private=False,
            )
        except (ValueError, RuntimeError) as exc:
            flash(str(exc), "danger")
            return redirect(url_for('upload_work'))

        work = ProviderWork(
            provider_id=current_user.id,
            image=stored_ref,
            description=description
        )

        db.session.add(work)
        db.session.commit()

        flash("Work uploaded successfully!", "success")
        return redirect(url_for('provider_dashboard'))

    return render_template('upload_work.html')


@app.route('/booking_image/<int:booking_id>')
@login_required
def booking_image(booking_id):
    """Serve private customer problem image only to the booking customer, assigned provider, or admin."""
    booking = Booking.query.get_or_404(booking_id)
    if current_user.id not in (booking.user_id, booking.provider_id) and current_user.role != 'admin':
        abort(403)
    if not booking.problem_image:
        abort(404)

    if booking.problem_image.startswith(PRIVATE_PREFIX):
        try:
            signed_url = get_private_image_signed_url(booking.problem_image, expires_in=300)
        except RuntimeError:
            abort(503)
        return redirect(signed_url)

    return send_from_directory(os.path.join('static', 'uploads', 'problems'), booking.problem_image)

def haversine(lat1, lon1, lat2, lon2):
    # Calculate distance in km
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1 
    dlat = lat2 - lat1 
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a)) 
    km = 6371 * c
    return km


def generate_token():
    """Generate a secure random token"""
    return secrets.token_urlsafe(32)


def create_notification(user_id, title, message, ntype='info', link=None):
    """Create a new notification for user"""
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=ntype,
        link=link
    )
    db.session.add(notification)
    db.session.commit()


def get_profile_completion(user):
    """Calculate user profile completion percentage"""
    fields = {
        'username': bool(user.username),
        'email': bool(user.email) and user.email_verified,
        'phone': bool(user.phone),
        'address': bool(user.address),
    }
    if user.role == 'provider':
        fields['services'] = bool(user.services)
    
    completed = sum(1 for v in fields.values() if v)
    total = len(fields)
    return int((completed / total) * 100)

@app.route('/verify_email/<token>')
def verify_email(token):
    verification = EmailVerificationToken.query.filter_by(token=token).first()
    
    if not verification or verification.expires_at < datetime.utcnow():
        flash("Verification link expired or invalid!", "danger")
        return redirect(url_for('login'))
    
    user = User.query.get(verification.user_id)
    user.email_verified = True
    db.session.delete(verification)
    db.session.commit()
    
    create_notification(user.id, "Email Verified", "Your email has been verified successfully!", "success")
    flash("Email verified successfully! You can now fully use the app.", "success")
    return redirect(url_for('login'))


@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        
        if user:
            # Clean old tokens
            PasswordResetToken.query.filter_by(user_id=user.id).delete()
            
            token = generate_token()
            reset_token = PasswordResetToken(user_id=user.id, token=token)
            db.session.add(reset_token)
            db.session.commit()
            
            create_notification(
                user.id, 
                "Password Reset Request", 
                "A password reset link has been sent to your email.",
                "info"
            )
            
        flash("If email exists, a reset link has been sent!", "info")
        return redirect(url_for('login'))
    
    return render_template('forgot_password.html')


@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    reset_token = PasswordResetToken.query.filter_by(token=token).first()
    
    if not reset_token or reset_token.expires_at < datetime.utcnow():
        flash("Reset link expired or invalid!", "danger")
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for('reset_password', token=token))
        
        if len(password) < 6:
            flash("Password must be at least 6 characters!", "danger")
            return redirect(url_for('reset_password', token=token))
        
        user = User.query.get(reset_token.user_id)
        user.password = generate_password_hash(password, method="pbkdf2:sha256", salt_length=8)
        db.session.delete(reset_token)
        db.session.commit()
        
        create_notification(user.id, "Password Changed", "Your password has been reset successfully!", "success")
        flash("Password reset successful! Please login.", "success")
        return redirect(url_for('login'))
    
    return render_template('reset_password.html', token=token)


@app.route('/notifications')
@login_required
def notifications():
    user_notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return render_template('notifications.html', notifications=user_notifications, unread_count=unread_count)


@app.route('/mark_notification_read/<int:notification_id>')
@login_required
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    if notification.user_id != current_user.id:
        abort(403)
    
    notification.is_read = True
    db.session.commit()
    
    if notification.link:
        return redirect(notification.link)
    return redirect(url_for('notifications'))


@app.route('/provider/<int:provider_id>')
@login_required
def provider_profile(provider_id):
    provider = User.query.get_or_404(provider_id)

    avg_rating = db.session.query(
        db.func.avg(Review.rating)
    ).filter_by(provider_id=provider.id).scalar() or 0

    return render_template(
        'provider_profile.html',
        provider=provider,
        avg_rating=round(avg_rating, 1)
    )
@app.route('/rate/<int:booking_id>', methods=['POST'])
@login_required
def rate_provider(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.id:
        abort(403)

    try:
        rating = int(request.form.get('rating', ''))
    except (ValueError, TypeError):
        flash("Please provide a valid rating between 1 and 5.", "danger")
        return redirect(url_for('user_dashboard'))

    if rating < 1 or rating > 5:
        flash("Rating must be between 1 and 5.", "danger")
        return redirect(url_for('user_dashboard'))

    comment = request.form.get('comment', '').strip()

    review = Review(
        booking_id=booking.id,
        provider_id=booking.provider_id,
        rating=rating,
        comment=comment
    )

    db.session.add(review)
    db.session.commit()

    flash("Thank you for your feedback!", "success")
    return redirect(url_for('user_dashboard'))

# ============ New Features ============

# Toggle Favorite
@app.route('/toggle_favorite/<int:service_id>', methods=['POST'])
@login_required
def toggle_favorite(service_id):
    service = Service.query.get_or_404(service_id)
    favorite = Favorite.query.filter_by(user_id=current_user.id, service_id=service_id).first()
    
    if favorite:
        db.session.delete(favorite)
        flash("Removed from favorites!", "info")
    else:
        new_favorite = Favorite(user_id=current_user.id, service_id=service_id)
        db.session.add(new_favorite)
        flash("Added to favorites!", "success")
    
    db.session.commit()
    return redirect(request.referrer or url_for('book_service'))

# View Favorites
@app.route('/favorites')
@login_required
def favorites():
    if current_user.role != 'customer':
        flash("Only customers can view favorites!", "danger")
        return redirect(url_for('user_dashboard'))
    
    favorite_services = db.session.query(Service).join(Favorite).filter(Favorite.user_id == current_user.id).all()
    return render_template('favorites.html', services=favorite_services)

# Initialize service categories
@app.route('/init_categories', methods=['POST'])
def init_categories():
    """Initialize default service categories - admin or ADMIN_INIT_TOKEN only."""
    expected_token = os.getenv('ADMIN_INIT_TOKEN', '').strip()
    provided_token = (
        request.headers.get('X-Admin-Token')
        or request.form.get('token')
        or request.args.get('token', '')
    )
    is_admin_user = current_user.is_authenticated and current_user.role == 'admin'
    has_valid_token = bool(expected_token) and secrets.compare_digest(provided_token, expected_token)
    if not (is_admin_user or has_valid_token):
        abort(403)

    if ServiceCategory.query.first():
        return "Categories already initialized"
    
    categories = [
        ServiceCategory(name="Plumbing", description="Plumbing repairs and installations", icon="bi-pipe"),
        ServiceCategory(name="Electrical", description="Electrical work and repairs", icon="bi-lightning"),
        ServiceCategory(name="Cleaning", description="Professional cleaning services", icon="bi-broom"),
        ServiceCategory(name="Painting", description="Interior and exterior painting", icon="bi-palette"),
        ServiceCategory(name="Carpentry", description="Carpentry and woodwork", icon="bi-hammer"),
        ServiceCategory(name="Flooring", description="Flooring installation and repair", icon="bi-house"),
        ServiceCategory(name="Appliances", description="Appliance repair and maintenance", icon="bi-tools"),
        ServiceCategory(name="Garden", description="Landscaping and garden services", icon="bi-flower1"),
    ]
    
    for cat in categories:
        db.session.add(cat)
    db.session.commit()
    return "Categories initialized successfully!"

# Register analytics blueprint
app.register_blueprint(analytics_bp)

# Analytics Dashboard Route
@app.route('/analytics-dashboard')
@login_required
def analytics_dashboard():
    """Display analytics dashboard (providers and admins only)."""
    if current_user.role not in ('admin', 'provider'):
        flash("Access denied! Analytics is only available to service providers and admins.", "danger")
        return redirect(url_for('user_dashboard'))
    return render_template('analytics_dashboard.html')

# Health Check Endpoint (for Render)
@app.route('/health')
def health_check():
    try:
        db.session.execute(db.text('SELECT 1'))
        return jsonify({'status': 'healthy', 'database': 'connected'}), 200
    except Exception:
        return jsonify({'status': 'unhealthy', 'database': 'disconnected'}), 503

# Error Handlers
def _render_error(status_code, title, message):
    if request.path.startswith('/api/'):
        return jsonify({'error': title}), status_code
    html = """
    {% extends "base.html" %}
    {% block title %}{{ status_code }} - {{ title }}{% endblock %}
    {% block content %}
    <div class="container py-5 text-center">
      <h1 class="display-4 fw-bold">{{ status_code }}</h1>
      <h3 class="mb-3">{{ title }}</h3>
      <p class="text-muted mb-4">{{ message }}</p>
      <a href="{{ url_for('home') }}" class="btn btn-primary">Return Home</a>
    </div>
    {% endblock %}
    """
    return render_template_string(html, status_code=status_code, title=title, message=message), status_code

@app.errorhandler(400)
def bad_request(error):
    return _render_error(400, "Bad Request", "Your request could not be processed.")

@app.errorhandler(403)
def forbidden(error):
    return _render_error(403, "Forbidden", "You do not have permission to access this resource.")

@app.errorhandler(404)
def not_found(error):
    return _render_error(404, "Page Not Found", "The requested page was not found.")

@app.errorhandler(413)
def payload_too_large(error):
    return _render_error(413, "File Too Large", "Uploaded file is too large. Maximum allowed size is 16 MB.")

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return _render_error(500, "Internal Server Error", "An unexpected error occurred. Please try again later.")

# Run app
if __name__ == "__main__":
    app.run(
        host='0.0.0.0',
        port=int(os.getenv('PORT', 5000)),
        debug=os.getenv('FLASK_DEBUG', 'false').strip().lower() == 'true'
    )
