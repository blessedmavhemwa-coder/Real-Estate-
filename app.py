from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, IntegerField, SelectField, DateField, TextAreaField, PasswordField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional
from datetime import datetime, date, time
import json
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://root:Netone2004#*@localhost/real_estate_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# ==================== CONTEXT PROCESSOR ====================
@app.context_processor
def utility_processor():
    """Makes current datetime available to all templates"""
    return {
        'now': datetime.now
    }


# ==================== DATABASE MODELS ====================
# These models exactly match your MySQL schema

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.Enum('admin', 'manager', 'agent', 'client'), default='client')
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Agent(db.Model):
    __tablename__ = 'Agents'
    agent_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(30))
    hire_date = db.Column(db.Date, nullable=False)
    commission_rate = db.Column(db.Numeric(3, 2), default=0.03)
    status = db.Column(db.Enum('Active', 'Inactive', 'On Leave'), default='Active')
    specialization = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    # Relationships
    listings = db.relationship('Listing', backref='agent', lazy='dynamic')
    appointments = db.relationship('Appointment', backref='agent', lazy='dynamic')
    transactions = db.relationship('Transaction', backref='agent', lazy='dynamic')

    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def get_listings_count(self):
        return self.listings.filter_by(status='Active').count()

    def get_total_sales(self):
        from sqlalchemy import func
        result = db.session.query(func.sum(Transaction.sale_price)).filter_by(agent_id=self.agent_id).scalar()
        return result or 0


class Client(db.Model):
    __tablename__ = 'Clients'
    client_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(30))
    client_type = db.Column(db.Enum('Buyer', 'Seller', 'Renter', 'Landlord'), nullable=False)
    budget_min = db.Column(db.Numeric(12, 2))
    budget_max = db.Column(db.Numeric(12, 2))
    preferred_locations = db.Column(db.Text)
    preferences = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Relationships
    user = db.relationship('User', backref='client_profile', foreign_keys=[user_id])
    appointments = db.relationship('Appointment', backref='client', lazy='dynamic')
    transactions = db.relationship('Transaction', backref='client', lazy='dynamic')
    contracts = db.relationship('Contract', backref='client', lazy='dynamic')

    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def get_preferences_dict(self):
        return json.loads(self.preferences) if self.preferences else {}


class Property(db.Model):
    __tablename__ = 'Properties'
    property_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(50), nullable=False)
    state = db.Column(db.String(50), nullable=False)
    zip_code = db.Column(db.String(10), nullable=False)
    property_type = db.Column(db.Enum('Single Family', 'Condo', 'Townhouse', 'Multi-Family', 'Commercial'),
                              nullable=False)
    bedrooms = db.Column(db.Integer)
    bathrooms = db.Column(db.Numeric(3, 1))
    square_metres = db.Column(db.Integer)
    lot_size = db.Column(db.Numeric(8, 2))
    year_built = db.Column(db.Integer)
    parking_spaces = db.Column(db.Integer)
    description = db.Column(db.Text)
    features = db.Column(db.JSON)  # SQLAlchemy JSON type
    status = db.Column(db.Enum('Available', 'Pending', 'Sold', 'Rented', 'Off Market'), default='Available')
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    # Relationships
    listings = db.relationship('Listing', backref='property', lazy='dynamic')
    history = db.relationship('PropertyHistory', backref='property', lazy='dynamic')

    def get_full_address(self):
        return f"{self.address}, {self.city}, {self.state} {self.zip_code}"

    def get_features_dict(self):
        """Return features as a dictionary"""
        # SQLAlchemy JSON column already returns a dict, no need for json.loads()
        if self.features is None:
            return {}
        # If it's already a dict, return it directly
        if isinstance(self.features, dict):
            return self.features
        # If it's a string (unlikely with SQLAlchemy JSON), try to parse it
        try:
            return json.loads(self.features) if self.features else {}
        except (TypeError, json.JSONDecodeError):
            return {}

    def get_current_listing(self):
        return self.listings.filter_by(status='Active').first()

    def get_price_per_sqm(self):
        listing = self.get_current_listing()
        if listing and self.square_metres and self.square_metres > 0:
            return float(listing.list_price) / self.square_metres
        return 0


class Listing(db.Model):
    __tablename__ = 'Listings'
    listing_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    property_id = db.Column(db.Integer, db.ForeignKey('Properties.property_id'), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey('Agents.agent_id'), nullable=False)
    listing_date = db.Column(db.Date, nullable=False)
    list_price = db.Column(db.Numeric(12, 2), nullable=False)
    listing_type = db.Column(db.Enum('Sale', 'Rent'), nullable=False)
    status = db.Column(db.Enum('Active', 'Expired', 'Withdrawn', 'Sold', 'Rented'), default='Active')
    commission_percentage = db.Column(db.Numeric(3, 2))
    marketing_description = db.Column(db.Text)

    # Relationships
    appointments = db.relationship('Appointment', backref='listing', lazy='dynamic')
    transactions = db.relationship('Transaction', backref='listing', uselist=False)

    def days_on_market(self):
        return (date.today() - self.listing_date).days

    def get_appointments_count(self):
        return self.appointments.count()


class Appointment(db.Model):
    __tablename__ = 'Appointments'
    appointment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    listing_id = db.Column(db.Integer, db.ForeignKey('Listings.listing_id'), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey('Clients.client_id'), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey('Agents.agent_id'), nullable=False)
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.Time, nullable=False)
    appointment_type = db.Column(db.Enum('Showing', 'Open House', 'Consultation', 'Inspection'), nullable=False)
    status = db.Column(db.Enum('Scheduled', 'Completed', 'Cancelled', 'No Show'), default='Scheduled')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    def __repr__(self):
        return f'<Appointment {self.appointment_id}>'


class Transaction(db.Model):
    __tablename__ = 'Transactions'
    transaction_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    listing_id = db.Column(db.Integer, db.ForeignKey('Listings.listing_id'), nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey('Clients.client_id'), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey('Agents.agent_id'), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False)
    sale_price = db.Column(db.Numeric(12, 2), nullable=False)
    commission_amount = db.Column(db.Numeric(12, 2))  # MySQL generates this
    commission_percentage = db.Column(db.Numeric(3, 2), nullable=False)
    transaction_type = db.Column(db.Enum('Sale', 'Rental', 'Lease'), nullable=False)
    closing_date = db.Column(db.Date)
    payment_method = db.Column(db.String(50))
    status = db.Column(db.Enum('Pending', 'Completed', 'Cancelled'), default='Pending')

    # Relationships
    contract = db.relationship('Contract', backref='transaction', uselist=False)


class Contract(db.Model):
    __tablename__ = 'Contracts'
    contract_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey('Transactions.transaction_id'), unique=True, nullable=False)
    client_id = db.Column(db.Integer, db.ForeignKey('Clients.client_id'), nullable=False)
    contract_date = db.Column(db.Date, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date)
    terms = db.Column(db.Text)
    contract_type = db.Column(
        db.Enum('Purchase Agreement', 'Listing Agreement', 'Lease Agreement', 'Buyer Representation'), nullable=False)
    status = db.Column(db.Enum('Active', 'Expired', 'Terminated', 'Completed'), default='Active')
    document_url = db.Column(db.String(500))


class PropertyHistory(db.Model):
    __tablename__ = 'Property_History'
    history_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    property_id = db.Column(db.Integer, db.ForeignKey('Properties.property_id'), nullable=False)
    change_date = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    field_changed = db.Column(db.String(50))
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)
    changed_by = db.Column(db.Integer)  # References agent_id but no FK constraint


# ==================== FORMS ====================

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])


class PropertyForm(FlaskForm):
    address = StringField('Address', validators=[DataRequired(), Length(max=255)])
    city = StringField('City', validators=[DataRequired(), Length(max=50)])
    state = StringField('State', validators=[DataRequired(), Length(max=50)])
    zip_code = StringField('ZIP Code', validators=[DataRequired(), Length(max=10)])
    property_type = SelectField('Property Type', choices=[
        ('Single Family', 'Single Family'),
        ('Condo', 'Condo'),
        ('Townhouse', 'Townhouse'),
        ('Multi-Family', 'Multi-Family'),
        ('Commercial', 'Commercial')
    ], validators=[DataRequired()])
    bedrooms = IntegerField('Bedrooms', validators=[Optional(), NumberRange(min=0, max=20)])
    bathrooms = FloatField('Bathrooms', validators=[Optional(), NumberRange(min=0, max=20)])
    square_metres = IntegerField('Square Meters', validators=[Optional(), NumberRange(min=1, max=10000)])
    lot_size = FloatField('Lot Size (sqm)', validators=[Optional(), NumberRange(min=0.1, max=10000)])  # Make sure this exists
    year_built = IntegerField('Year Built', validators=[Optional(), NumberRange(min=1800, max=2025)])
    parking_spaces = IntegerField('Parking Spaces', validators=[Optional(), NumberRange(min=0, max=50)])
    description = TextAreaField('Description', validators=[Optional()])
    status = SelectField('Status', choices=[
        ('Available', 'Available'),
        ('Pending', 'Pending'),
        ('Sold', 'Sold'),
        ('Rented', 'Rented'),
        ('Off Market', 'Off Market')
    ], default='Available')


class ListingForm(FlaskForm):
    list_price = FloatField('List Price', validators=[DataRequired(), NumberRange(min=1000)])
    listing_type = SelectField('Listing Type', choices=[('Sale', 'For Sale'), ('Rent', 'For Rent')],
                               validators=[DataRequired()])
    listing_date = DateField('Listing Date', default=date.today, validators=[DataRequired()])
    commission_percentage = FloatField('Commission %', validators=[Optional(), NumberRange(min=0.5, max=10)])
    marketing_description = TextAreaField('Marketing Description', validators=[Optional()])


class AppointmentForm(FlaskForm):
    appointment_date = DateField('Date', validators=[DataRequired()])
    appointment_time = StringField('Time (HH:MM)', validators=[DataRequired()])
    appointment_type = SelectField('Type', choices=[
        ('Showing', 'Property Showing'),
        ('Open House', 'Open House'),
        ('Consultation', 'Consultation'),
        ('Inspection', 'Inspection')
    ], validators=[DataRequired()])
    notes = TextAreaField('Notes', validators=[Optional()])


# ==================== USER AUTHENTICATION ====================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data) and user.is_active:
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid username or password', 'danger')
    return render_template('login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'client')

        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))

        user = User(username=username, email=email, role=role)
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


# ==================== MAIN ROUTES ====================

@app.route('/')
def index():
    """Homepage with featured properties"""
    featured_properties = Property.query.filter_by(status='Available').limit(6).all()
    total_properties = Property.query.count()
    active_listings = Listing.query.filter_by(status='Active').count()
    total_agents = Agent.query.filter_by(status='Active').count()

    # Get cities with most properties
    cities = db.session.query(
        Property.city,
        db.func.count(Property.property_id).label('count')
    ).group_by(Property.city).order_by(db.desc('count')).limit(5).all()

    return render_template('index.html',
                           featured_properties=featured_properties,
                           total_properties=total_properties,
                           active_listings=active_listings,
                           total_agents=total_agents,
                           cities=cities)


@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard based on role"""
    if current_user.role == 'admin':
        # Admin dashboard
        total_users = User.query.count()
        total_properties = Property.query.count()
        total_transactions = Transaction.query.count()
        total_commission = db.session.query(db.func.sum(Transaction.commission_amount)).scalar() or 0

        recent_transactions = Transaction.query.order_by(Transaction.transaction_date.desc()).limit(5).all()

        # Property type distribution
        property_types = db.session.query(
            Property.property_type,
            db.func.count().label('count')
        ).group_by(Property.property_type).all()

        return render_template('admin_dashboard.html',
                               total_users=total_users,
                               total_properties=total_properties,
                               total_transactions=total_transactions,
                               total_commission=total_commission,
                               recent_transactions=recent_transactions,
                               property_types=property_types)

    elif current_user.role == 'agent':
        # Agent dashboard - Fixed: Use email to find agent
        agent = Agent.query.filter_by(email=current_user.email).first()

        if not agent:
            flash('Agent profile not found. Please contact administrator.', 'danger')
            return redirect(url_for('index'))

        active_listings = Listing.query.filter_by(agent_id=agent.agent_id, status='Active').all()
        upcoming_appointments = Appointment.query.filter_by(
            agent_id=agent.agent_id,
            status='Scheduled'
        ).filter(Appointment.appointment_date >= date.today()).order_by(
            Appointment.appointment_date, Appointment.appointment_time
        ).limit(5).all()

        recent_transactions = Transaction.query.filter_by(agent_id=agent.agent_id).order_by(
            Transaction.transaction_date.desc()
        ).limit(5).all()

        return render_template('agent_dashboard.html',
                               agent=agent,
                               active_listings=active_listings,
                               upcoming_appointments=upcoming_appointments,
                               recent_transactions=recent_transactions)

    else:  # client role
        # Client dashboard - Fixed: Use email to find client
        client = Client.query.filter_by(email=current_user.email).first()

        saved_searches = []
        favorite_properties = []
        appointments = []

        if client:
            appointments = Appointment.query.filter_by(client_id=client.client_id).order_by(
                Appointment.appointment_date.desc()
            ).limit(5).all()

        return render_template('client_dashboard.html',
                               client=client,
                               saved_searches=saved_searches,
                               favorite_properties=favorite_properties,
                               appointments=appointments)


@app.route('/properties')
def properties():
    """List all properties with advanced filtering"""
    page = request.args.get('page', 1, type=int)
    per_page = 9

    # Build query
    query = Property.query.filter_by(status='Available')

    # Apply filters
    if request.args.get('city'):
        query = query.filter(Property.city == request.args.get('city'))

    if request.args.get('property_type'):
        query = query.filter(Property.property_type == request.args.get('property_type'))

    if request.args.get('min_price'):
        query = query.join(Listing).filter(Listing.list_price >= float(request.args.get('min_price')))

    if request.args.get('max_price'):
        query = query.join(Listing).filter(Listing.list_price <= float(request.args.get('max_price')))

    if request.args.get('min_bedrooms'):
        query = query.filter(Property.bedrooms >= int(request.args.get('min_bedrooms')))

    if request.args.get('min_sqm'):
        query = query.filter(Property.square_metres >= int(request.args.get('min_sqm')))

    # Get unique cities for filter dropdown
    cities = db.session.query(Property.city).distinct().all()
    cities = [c[0] for c in cities]

    # Paginate results
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    properties = pagination.items

    return render_template('properties.html',
                           properties=properties,
                           pagination=pagination,
                           cities=cities)


@app.route('/property/<int:property_id>')
def property_detail(property_id):
    """View single property details"""
    property = Property.query.get_or_404(property_id)
    current_listing = property.get_current_listing()

    # Similar properties (same city, similar price range)
    similar_properties = []
    if current_listing:
        similar_properties = Property.query.join(Listing).filter(
            Property.city == property.city,
            Property.property_id != property_id,
            Listing.status == 'Active',
            Listing.list_price.between(
                float(current_listing.list_price) * 0.7,
                float(current_listing.list_price) * 1.3
            )
        ).limit(3).all()

    # Get property history
    history = PropertyHistory.query.filter_by(property_id=property_id).order_by(
        PropertyHistory.change_date.desc()
    ).limit(10).all()

    # Get agent names for history
    for h in history:
        if h.changed_by:
            agent = Agent.query.get(h.changed_by)
            h.agent_name = agent.full_name() if agent else 'Unknown'
        else:
            h.agent_name = 'System'

    return render_template('property_detail.html',
                           property=property,
                           current_listing=current_listing,
                           similar_properties=similar_properties,
                           history=history)


@app.route('/property/add', methods=['GET', 'POST'])
@login_required
def add_property():
    """Add new property"""
    if current_user.role not in ['admin', 'agent']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    form = PropertyForm()

    if form.validate_on_submit():
        # Convert form data to JSON for features
        features = {
            'central_air': request.form.get('central_air') == 'on',
            'fireplace': request.form.get('fireplace') == 'on',
            'pool': request.form.get('pool') == 'on',
            'basement': request.form.get('basement') == 'on',
            'furnished': request.form.get('furnished') == 'on',
            'balcony': request.form.get('balcony') == 'on',
            'elevator': request.form.get('elevator') == 'on',
            'security': request.form.get('security') == 'on'
        }

        property = Property(
            address=form.address.data,
            city=form.city.data,
            state=form.state.data,
            zip_code=form.zip_code.data,
            property_type=form.property_type.data,
            bedrooms=form.bedrooms.data,
            bathrooms=form.bathrooms.data,
            square_metres=form.square_metres.data,
            lot_size=form.lot_size.data,
            year_built=form.year_built.data,
            parking_spaces=form.parking_spaces.data,
            description=form.description.data,
            features=features,  # Pass the dict directly, SQLAlchemy will handle JSON serialization
            status=form.status.data
        )

        db.session.add(property)
        db.session.commit()

        flash('Property added successfully!', 'success')
        return redirect(url_for('property_detail', property_id=property.property_id))

    return render_template('property_form.html', form=form, title='Add Property')


@app.route('/property/<int:property_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_property(property_id):
    """Edit property"""
    property = Property.query.get_or_404(property_id)

    if current_user.role not in ['admin', 'agent']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    form = PropertyForm(obj=property)

    if form.validate_on_submit():
        # Store old values for history
        old_values = {
            'address': property.address,
            'status': property.status
        }

        # Update property
        property.address = form.address.data
        property.city = form.city.data
        property.state = form.state.data
        property.zip_code = form.zip_code.data
        property.property_type = form.property_type.data
        property.bedrooms = form.bedrooms.data
        property.bathrooms = form.bathrooms.data
        property.square_metres = form.square_metres.data
        property.lot_size = form.lot_size.data
        property.year_built = form.year_built.data
        property.parking_spaces = form.parking_spaces.data
        property.description = form.description.data
        property.status = form.status.data

        # Log change in history
        history = PropertyHistory(
            property_id=property_id,
            field_changed='property_details',
            old_value=str(old_values),
            new_value='Property details updated',
            changed_by=current_user.id if current_user.role == 'agent' else None
        )
        db.session.add(history)
        db.session.commit()

        flash('Property updated successfully!', 'success')
        return redirect(url_for('property_detail', property_id=property.property_id))

    return render_template('property_form.html', form=form, property=property, title='Edit Property')


@app.route('/property/<int:property_id>/delete', methods=['POST'])
@login_required
def delete_property(property_id):
    """Delete a property"""
    property = Property.query.get_or_404(property_id)

    # Check permission
    if current_user.role not in ['admin', 'agent']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    # For agents, check if they own this property
    if current_user.role == 'agent':
        agent = Agent.query.filter_by(email=current_user.email).first()
        listing = Listing.query.filter_by(property_id=property_id).first()
        if not agent or (listing and listing.agent_id != agent.agent_id):
            flash('You can only delete your own listings', 'danger')
            return redirect(url_for('property_detail', property_id=property_id))

    try:
        # Store info for flash message
        property_address = property.get_full_address()

        # Delete the property (cascades to listings, appointments, etc. due to foreign keys)
        db.session.delete(property)
        db.session.commit()

        flash(f'Property "{property_address}" has been successfully deleted', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting property: {str(e)}', 'danger')

    return redirect(url_for('properties'))

@app.route('/property/<int:property_id>/list', methods=['GET', 'POST'])
@login_required
def create_listing(property_id):
    """Create listing for property"""
    property = Property.query.get_or_404(property_id)

    if current_user.role not in ['admin', 'agent']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    # Fixed: Use email to find agent
    agent = None
    if current_user.role == 'agent':
        agent = Agent.query.filter_by(email=current_user.email).first()
        if not agent:
            flash('Agent profile not found', 'danger')
            return redirect(url_for('index'))

    form = ListingForm()

    if form.validate_on_submit():
        listing = Listing(
            property_id=property_id,
            agent_id=agent.agent_id if agent else request.form.get('agent_id'),
            listing_date=form.listing_date.data,
            list_price=form.list_price.data,
            listing_type=form.listing_type.data,
            commission_percentage=form.commission_percentage.data or (agent.commission_rate if agent else 0.03),
            marketing_description=form.marketing_description.data,
            status='Active'
        )

        db.session.add(listing)
        db.session.commit()

        flash('Listing created successfully!', 'success')
        return redirect(url_for('property_detail', property_id=property_id))

    return render_template('listing_form.html', form=form, property=property)


# ==================== AGENT ROUTES ====================

@app.route('/agents')
def agents():
    """List all agents"""
    # Get all active agents
    agents_list = Agent.query.filter_by(status='Active').all()

    # Get performance stats for each agent
    agent_stats = []
    for agent in agents_list:
        listings_count = Listing.query.filter_by(agent_id=agent.agent_id, status='Active').count()
        transactions_count = Transaction.query.filter_by(agent_id=agent.agent_id).count()
        total_sales = db.session.query(db.func.sum(Transaction.sale_price)).filter_by(
            agent_id=agent.agent_id).scalar() or 0

        agent_stats.append({
            'agent': agent,
            'listings': listings_count,
            'transactions': transactions_count,
            'total_sales': total_sales
        })

    return render_template('agents.html', agent_stats=agent_stats)


@app.route('/agent/<int:agent_id>')
def agent_detail(agent_id):
    """View agent profile and listings"""
    agent = Agent.query.get_or_404(agent_id)

    # Get agent's active listings
    active_listings = Listing.query.filter_by(agent_id=agent_id, status='Active').all()

    # Get agent's recent transactions
    recent_transactions = Transaction.query.filter_by(agent_id=agent_id).order_by(
        Transaction.transaction_date.desc()
    ).limit(5).all()

    # Calculate agent stats
    total_listings = Listing.query.filter_by(agent_id=agent_id).count()
    total_transactions = Transaction.query.filter_by(agent_id=agent_id).count()
    total_sales = db.session.query(db.func.sum(Transaction.sale_price)).filter_by(agent_id=agent_id).scalar() or 0
    total_commission = db.session.query(db.func.sum(Transaction.commission_amount)).filter_by(
        agent_id=agent_id).scalar() or 0

    # Get upcoming appointments
    upcoming_appointments = Appointment.query.filter_by(
        agent_id=agent_id,
        status='Scheduled'
    ).filter(Appointment.appointment_date >= date.today()).order_by(
        Appointment.appointment_date
    ).limit(5).all()

    return render_template('agent_detail.html',
                           agent=agent,
                           active_listings=active_listings,
                           recent_transactions=recent_transactions,
                           total_listings=total_listings,
                           total_transactions=total_transactions,
                           total_sales=total_sales,
                           total_commission=total_commission,
                           upcoming_appointments=upcoming_appointments)


# ==================== APPOINTMENT ROUTES ====================

@app.route('/appointments')
@login_required
def appointments():
    """View appointments"""
    appointments_list = []

    if current_user.role == 'agent':
        # Fixed: Use email to find agent
        agent = Agent.query.filter_by(email=current_user.email).first()
        if agent:
            appointments_list = Appointment.query.filter_by(agent_id=agent.agent_id).order_by(
                Appointment.appointment_date.desc()
            ).all()

    elif current_user.role == 'client':
        # Fixed: Use email to find client
        client = Client.query.filter_by(email=current_user.email).first()
        if client:
            appointments_list = Appointment.query.filter_by(client_id=client.client_id).order_by(
                Appointment.appointment_date.desc()
            ).all()

    elif current_user.role == 'admin':
        appointments_list = Appointment.query.order_by(Appointment.appointment_date.desc()).all()

    return render_template('appointments.html', appointments=appointments_list)


@app.route('/appointment/schedule/<int:listing_id>', methods=['GET', 'POST'])
@login_required
def schedule_appointment(listing_id):
    """Schedule appointment for listing"""
    listing = Listing.query.get_or_404(listing_id)

    if current_user.role != 'client':
        flash('Only clients can schedule appointments', 'danger')
        return redirect(url_for('property_detail', property_id=listing.property_id))

    # Fixed: Use email to find client
    client = Client.query.filter_by(email=current_user.email).first()
    if not client:
        flash('Please complete your client profile first', 'warning')
        return redirect(url_for('dashboard'))

    form = AppointmentForm()

    if form.validate_on_submit():
        # Parse time string
        try:
            appointment_time = datetime.strptime(form.appointment_time.data, '%H:%M').time()
        except:
            flash('Invalid time format. Please use HH:MM', 'danger')
            return render_template('appointment_form.html', form=form, listing=listing)

        appointment = Appointment(
            listing_id=listing_id,
            client_id=client.client_id,
            agent_id=listing.agent_id,
            appointment_date=form.appointment_date.data,
            appointment_time=appointment_time,
            appointment_type=form.appointment_type.data,
            notes=form.notes.data,
            status='Scheduled'
        )

        db.session.add(appointment)
        db.session.commit()

        flash('Appointment scheduled successfully!', 'success')
        return redirect(url_for('appointments'))

    return render_template('appointment_form.html', form=form, listing=listing)


@app.route('/appointment/cancel/<int:appointment_id>', methods=['POST'])
@login_required
def cancel_appointment(appointment_id):
    """Cancel an appointment"""
    appointment = Appointment.query.get_or_404(appointment_id)

    # Check if user has permission to cancel - Fixed: Use email instead of user_id
    if current_user.role == 'client':
        client = Client.query.filter_by(email=current_user.email).first()
        if not client or appointment.client_id != client.client_id:
            return jsonify({'success': False, 'error': 'Permission denied'})
    elif current_user.role == 'agent':
        agent = Agent.query.filter_by(email=current_user.email).first()
        if not agent or appointment.agent_id != agent.agent_id:
            return jsonify({'success': False, 'error': 'Permission denied'})
    elif current_user.role != 'admin':
        return jsonify({'success': False, 'error': 'Permission denied'})

    appointment.status = 'Cancelled'
    db.session.commit()

    return jsonify({'success': True})


# ==================== REPORTS ROUTES ====================

@app.route('/reports')
@login_required
def reports():
    """Reporting dashboard - Main reports page"""
    if current_user.role not in ['admin', 'manager']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    from datetime import datetime, timedelta
    from sqlalchemy import text

    # Get first day of current month
    first_day = datetime.now().replace(day=1).date()

    # Calculate monthly revenue
    result = db.session.execute(
        text("SELECT COALESCE(SUM(sale_price), 0) FROM Transactions WHERE transaction_date >= :first_day"),
        {'first_day': first_day}
    ).scalar() or 0
    monthly_revenue = float(result) if result else 0

    # Get total transactions this month
    result = db.session.execute(
        text("SELECT COUNT(*) FROM Transactions WHERE transaction_date >= :first_day"),
        {'first_day': first_day}
    ).scalar() or 0
    monthly_transactions = result

    # Get total commission this month
    result = db.session.execute(
        text("SELECT COALESCE(SUM(commission_amount), 0) FROM Transactions WHERE transaction_date >= :first_day"),
        {'first_day': first_day}
    ).scalar() or 0
    monthly_commission = float(result) if result else 0

    # Calculate additional stats
    total_properties = Property.query.count()
    active_listings = Listing.query.filter_by(status='Active').count()
    total_agents = Agent.query.filter_by(status='Active').count()

    stats = {
        'total_properties': total_properties,
        'active_listings': active_listings,
        'total_agents': total_agents,
        'monthly_revenue': monthly_revenue,
        'monthly_transactions': monthly_transactions,
        'monthly_commission': monthly_commission
    }

    return render_template('reports/index.html', stats=stats)


@app.route('/reports/sales')
@login_required
def reports_sales():
    """Sales performance report"""
    if current_user.role not in ['admin', 'manager']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    from datetime import datetime, timedelta
    from sqlalchemy import text

    # Get date range from request
    period = request.args.get('period', 'month')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # Set date range based on period
    today = date.today()
    if period == 'week':
        start = today - timedelta(days=7)
        end = today
    elif period == 'month':
        start = today - timedelta(days=30)
        end = today
    elif period == 'quarter':
        start = today - timedelta(days=90)
        end = today
    elif period == 'year':
        start = today - timedelta(days=365)
        end = today
    elif period == 'custom' and start_date and end_date:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
    else:
        start = today - timedelta(days=30)
        end = today

    # Daily sales data
    daily_sales = db.session.execute(
        text("""
            SELECT 
                DATE(transaction_date) as sale_date,
                COUNT(*) as transaction_count,
                COALESCE(SUM(sale_price), 0) as total_sales,
                COALESCE(SUM(commission_amount), 0) as total_commission
            FROM Transactions
            WHERE transaction_date BETWEEN :start AND :end
            GROUP BY DATE(transaction_date)
            ORDER BY sale_date
        """),
        {'start': start, 'end': end}
    ).fetchall()

    # Sales by property type
    sales_by_type = db.session.execute(
        text("""
            SELECT 
                p.property_type,
                COUNT(t.transaction_id) as count,
                COALESCE(SUM(t.sale_price), 0) as total,
                AVG(t.sale_price) as average,
                COALESCE(SUM(t.commission_amount), 0) as commission
            FROM Transactions t
            JOIN Listings l ON t.listing_id = l.listing_id
            JOIN Properties p ON l.property_id = p.property_id
            WHERE t.transaction_date BETWEEN :start AND :end
            GROUP BY p.property_type
            ORDER BY total DESC
        """),
        {'start': start, 'end': end}
    ).fetchall()

    # Sales by agent
    sales_by_agent = db.session.execute(
        text("""
            SELECT 
                a.agent_id,
                CONCAT(a.first_name, ' ', a.last_name) as agent_name,
                COUNT(t.transaction_id) as deals,
                COALESCE(SUM(t.sale_price), 0) as volume,
                COALESCE(SUM(t.commission_amount), 0) as commission,
                AVG(t.sale_price) as avg_deal
            FROM Agents a
            LEFT JOIN Transactions t ON a.agent_id = t.agent_id 
                AND t.transaction_date BETWEEN :start AND :end
            WHERE a.status = 'Active'
            GROUP BY a.agent_id
            ORDER BY volume DESC
        """),
        {'start': start, 'end': end}
    ).fetchall()

    # Summary statistics
    summary_result = db.session.execute(
        text("""
            SELECT 
                COUNT(DISTINCT transaction_id) as total_transactions,
                COALESCE(SUM(sale_price), 0) as total_revenue,
                COALESCE(SUM(commission_amount), 0) as total_commission,
                AVG(sale_price) as avg_sale_price,
                COUNT(DISTINCT agent_id) as active_agents,
                COUNT(DISTINCT client_id) as unique_clients
            FROM Transactions
            WHERE transaction_date BETWEEN :start AND :end
        """),
        {'start': start, 'end': end}
    ).first()

    # Create a summary object with default values
    class Summary:
        def __init__(self, data):
            self.total_transactions = data[0] if data and data[0] else 0
            self.total_revenue = float(data[1]) if data and data[1] else 0
            self.total_commission = float(data[2]) if data and data[2] else 0
            self.avg_sale_price = float(data[3]) if data and data[3] else 0
            self.active_agents = data[4] if data and data[4] else 0
            self.unique_clients = data[5] if data and data[5] else 0

    summary = Summary(summary_result) if summary_result else Summary([0, 0, 0, 0, 0, 0])

    return render_template('reports/sales_report.html',
                           daily_sales=daily_sales,
                           sales_by_type=sales_by_type,
                           sales_by_agent=sales_by_agent,
                           summary=summary,
                           period=period,
                           start_date=start,
                           end_date=end)


@app.route('/reports/agents')
@login_required
def reports_agents():
    """Agent performance report"""
    if current_user.role not in ['admin', 'manager']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    from datetime import datetime
    from sqlalchemy import text

    # Get all agents with their performance metrics
    agents_data = db.session.execute(
        text("""
            SELECT 
                a.agent_id,
                CONCAT(a.first_name, ' ', a.last_name) as agent_name,
                a.email,
                a.phone,
                a.hire_date,
                a.specialization,
                a.commission_rate,
                a.status,
                COUNT(DISTINCT l.listing_id) as total_listings,
                COUNT(DISTINCT CASE WHEN l.status = 'Active' THEN l.listing_id END) as active_listings,
                COUNT(DISTINCT t.transaction_id) as total_deals,
                COALESCE(SUM(t.sale_price), 0) as total_sales,
                COALESCE(SUM(t.commission_amount), 0) as total_commission,
                COALESCE(AVG(t.sale_price), 0) as avg_deal_size,
                COUNT(DISTINCT ap.appointment_id) as total_appointments,
                COUNT(DISTINCT CASE WHEN ap.status = 'Completed' THEN ap.appointment_id END) as completed_appointments,
                CASE 
                    WHEN COUNT(DISTINCT t.transaction_id) > 0 
                    THEN ROUND(COUNT(DISTINCT t.transaction_id) * 100.0 / NULLIF(COUNT(DISTINCT l.listing_id), 0), 2)
                    ELSE 0 
                END as conversion_rate
            FROM Agents a
            LEFT JOIN Listings l ON a.agent_id = l.agent_id
            LEFT JOIN Transactions t ON a.agent_id = t.agent_id
            LEFT JOIN Appointments ap ON a.agent_id = ap.agent_id
            GROUP BY a.agent_id
            ORDER BY total_sales DESC
        """)
    ).fetchall()

    # Monthly performance trend
    monthly_trend = db.session.execute(
        text("""
            SELECT 
                DATE_FORMAT(t.transaction_date, '%Y-%m') as month,
                COUNT(t.transaction_id) as deals,
                COALESCE(SUM(t.sale_price), 0) as volume
            FROM Transactions t
            WHERE t.transaction_date >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
            GROUP BY DATE_FORMAT(t.transaction_date, '%Y-%m')
            ORDER BY month
        """)
    ).fetchall()

    # Top performers this month
    current_month_start = date.today().replace(day=1)
    top_performers = db.session.execute(
        text("""
            SELECT 
                CONCAT(a.first_name, ' ', a.last_name) as agent_name,
                COUNT(t.transaction_id) as deals,
                COALESCE(SUM(t.sale_price), 0) as volume
            FROM Agents a
            JOIN Transactions t ON a.agent_id = t.agent_id
            WHERE t.transaction_date >= :month_start
            GROUP BY a.agent_id
            ORDER BY volume DESC
            LIMIT 5
        """),
        {'month_start': current_month_start}
    ).fetchall()

    return render_template('reports/agent_report.html',
                           agents_data=agents_data,
                           monthly_trend=monthly_trend,
                           top_performers=top_performers)


@app.route('/reports/properties')
@login_required
def reports_properties():
    """Property inventory and market analysis report"""
    if current_user.role not in ['admin', 'manager']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    from sqlalchemy import text

    # Property inventory summary
    inventory = db.session.execute(
        text("""
            SELECT 
                property_type,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) as available,
                SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status = 'Sold' THEN 1 ELSE 0 END) as sold,
                SUM(CASE WHEN status = 'Rented' THEN 1 ELSE 0 END) as rented,
                AVG(square_metres) as avg_size,
                AVG(year_built) as avg_year
            FROM Properties
            GROUP BY property_type
        """)
    ).fetchall()

    # Price analysis by city
    price_analysis = db.session.execute(
        text("""
            SELECT 
                p.city,
                p.property_type,
                COUNT(*) as listing_count,
                MIN(l.list_price) as min_price,
                AVG(l.list_price) as avg_price,
                MAX(l.list_price) as max_price,
                AVG(l.list_price / NULLIF(p.square_metres, 0)) as avg_price_per_sqm
            FROM Properties p
            JOIN Listings l ON p.property_id = l.property_id
            WHERE l.status = 'Active'
            GROUP BY p.city, p.property_type
            HAVING COUNT(*) >= 3
            ORDER BY p.city, avg_price DESC
        """)
    ).fetchall()

    # Market trends (days on market)
    market_trends = db.session.execute(
        text("""
            SELECT 
                p.property_type,
                AVG(DATEDIFF(COALESCE(t.transaction_date, CURDATE()), l.listing_date)) as avg_days_on_market,
                COUNT(l.listing_id) as total_listings,
                SUM(CASE WHEN t.transaction_id IS NOT NULL THEN 1 ELSE 0 END) as sold_count,
                ROUND(SUM(CASE WHEN t.transaction_id IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as sell_through_rate
            FROM Listings l
            JOIN Properties p ON l.property_id = p.property_id
            LEFT JOIN Transactions t ON l.listing_id = t.listing_id
            WHERE l.listing_date >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
            GROUP BY p.property_type
        """)
    ).fetchall()

    # Geographic distribution
    geo_distribution = db.session.execute(
        text("""
            SELECT 
                city,
                COUNT(*) as property_count,
                COUNT(DISTINCT CASE WHEN status = 'Available' THEN property_id END) as available_count
            FROM Properties
            GROUP BY city
            ORDER BY property_count DESC
            LIMIT 10
        """)
    ).fetchall()

    return render_template('reports/property_report.html',
                           inventory=inventory,
                           price_analysis=price_analysis,
                           market_trends=market_trends,
                           geo_distribution=geo_distribution)


@app.route('/reports/financial')
@login_required
def reports_financial():
    """Financial performance report"""
    if current_user.role not in ['admin', 'manager']:
        flash('Access denied', 'danger')
        return redirect(url_for('index'))

    from datetime import datetime
    from sqlalchemy import text

    # Monthly financial summary for the last 12 months
    monthly_financials_raw = db.session.execute(
        text("""
            SELECT 
                DATE_FORMAT(transaction_date, '%Y-%m') as month,
                COUNT(*) as transactions,
                COALESCE(SUM(sale_price), 0) as revenue,
                COALESCE(SUM(commission_amount), 0) as commission,
                COALESCE(AVG(sale_price), 0) as avg_ticket_size
            FROM Transactions
            WHERE transaction_date >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
            GROUP BY DATE_FORMAT(transaction_date, '%Y-%m')
            ORDER BY month
        """)
    ).fetchall()

    # Convert to list of dictionaries for JSON serialization
    monthly_financials = []
    for row in monthly_financials_raw:
        monthly_financials.append({
            'month': row[0],
            'transactions': row[1],
            'revenue': float(row[2]) if row[2] else 0,
            'commission': float(row[3]) if row[3] else 0,
            'avg_ticket_size': float(row[4]) if row[4] else 0
        })

    # Commission analysis
    commission_analysis_raw = db.session.execute(
        text("""
            SELECT 
                a.agent_id,
                CONCAT(a.first_name, ' ', a.last_name) as agent_name,
                COUNT(t.transaction_id) as deals,
                COALESCE(SUM(t.sale_price), 0) as volume,
                AVG(t.commission_percentage) as avg_commission_rate,
                COALESCE(SUM(t.commission_amount), 0) as total_commission
            FROM Agents a
            LEFT JOIN Transactions t ON a.agent_id = t.agent_id
                AND t.transaction_date >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
            GROUP BY a.agent_id
            HAVING deals > 0
            ORDER BY total_commission DESC
        """)
    ).fetchall()

    # Convert to list of dictionaries for JSON serialization
    commission_analysis = []
    for row in commission_analysis_raw:
        commission_analysis.append({
            'agent_id': row[0],
            'agent_name': row[1],
            'deals': row[2],
            'volume': float(row[3]) if row[3] else 0,
            'avg_commission_rate': float(row[4]) if row[4] else 0,
            'total_commission': float(row[5]) if row[5] else 0
        })

    # Payment method distribution
    payment_methods_raw = db.session.execute(
        text("""
            SELECT 
                payment_method,
                COUNT(*) as count,
                COALESCE(SUM(sale_price), 0) as total,
                COALESCE(AVG(sale_price), 0) as average
            FROM Transactions
            WHERE payment_method IS NOT NULL
            GROUP BY payment_method
            ORDER BY total DESC
        """)
    ).fetchall()

    # Convert to list of dictionaries for JSON serialization
    payment_methods = []
    for row in payment_methods_raw:
        payment_methods.append({
            'payment_method': row[0],
            'count': row[1],
            'total': float(row[2]) if row[2] else 0,
            'average': float(row[3]) if row[3] else 0
        })

    # Year-over-year comparison
    current_year = date.today().year
    previous_year = current_year - 1

    yoy_comparison_raw = db.session.execute(
        text("""
            SELECT 
                'Current Year' as period,
                COUNT(*) as transactions,
                COALESCE(SUM(sale_price), 0) as revenue,
                COALESCE(SUM(commission_amount), 0) as commission
            FROM Transactions
            WHERE YEAR(transaction_date) = :current_year
            UNION ALL
            SELECT 
                'Previous Year' as period,
                COUNT(*) as transactions,
                COALESCE(SUM(sale_price), 0) as revenue,
                COALESCE(SUM(commission_amount), 0) as commission
            FROM Transactions
            WHERE YEAR(transaction_date) = :previous_year
        """),
        {'current_year': current_year, 'previous_year': previous_year}
    ).fetchall()

    # Convert to list of dictionaries for JSON serialization
    yoy_comparison = []
    for row in yoy_comparison_raw:
        yoy_comparison.append([
            row[0],  # period
            row[1],  # transactions
            float(row[2]) if row[2] else 0,  # revenue
            float(row[3]) if row[3] else 0  # commission
        ])

    return render_template('reports/financial_report.html',
                           monthly_financials=monthly_financials,
                           commission_analysis=commission_analysis,
                           payment_methods=payment_methods,
                           yoy_comparison=yoy_comparison,
                           current_year=current_year,
                           previous_year=previous_year)


@app.route('/reports/export/<report_type>')
@login_required
def reports_export(report_type):
    """Export report data as CSV"""
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': 'Access denied'}), 403

    from io import StringIO
    import csv
    from flask import make_response
    from datetime import datetime
    from sqlalchemy import text

    # Create CSV data based on report type
    si = StringIO()
    cw = csv.writer(si)

    if report_type == 'sales':
        # Sales report export
        cw.writerow(['Date', 'Transactions', 'Revenue', 'Commission'])
        data = db.session.execute(
            text("""
                SELECT 
                    DATE(transaction_date) as date,
                    COUNT(*) as transactions,
                    SUM(sale_price) as revenue,
                    SUM(commission_amount) as commission
                FROM Transactions
                GROUP BY DATE(transaction_date)
                ORDER BY date DESC
                LIMIT 100
            """)
        ).fetchall()
        for row in data:
            cw.writerow(row)
        filename = f"sales_report_{datetime.now().strftime('%Y%m%d')}.csv"

    elif report_type == 'agents':
        # Agent performance export
        cw.writerow(['Agent', 'Deals', 'Volume', 'Commission', 'Conversion Rate'])
        data = db.session.execute(
            text("""
                SELECT 
                    CONCAT(a.first_name, ' ', a.last_name) as agent,
                    COUNT(DISTINCT t.transaction_id) as deals,
                    COALESCE(SUM(t.sale_price), 0) as volume,
                    COALESCE(SUM(t.commission_amount), 0) as commission,
                    ROUND(COUNT(DISTINCT t.transaction_id) * 100.0 / NULLIF(COUNT(DISTINCT l.listing_id), 0), 2) as conversion
                FROM Agents a
                LEFT JOIN Listings l ON a.agent_id = l.agent_id
                LEFT JOIN Transactions t ON a.agent_id = t.agent_id
                GROUP BY a.agent_id
                ORDER BY volume DESC
            """)
        ).fetchall()
        for row in data:
            cw.writerow(row)
        filename = f"agent_report_{datetime.now().strftime('%Y%m%d')}.csv"

    elif report_type == 'properties':
        # Property inventory export
        cw.writerow(['Type', 'Total', 'Available', 'Avg Price', 'Avg Size'])
        data = db.session.execute(
            text("""
                SELECT 
                    p.property_type,
                    COUNT(*) as total,
                    SUM(CASE WHEN p.status = 'Available' THEN 1 ELSE 0 END) as available,
                    AVG(l.list_price) as avg_price,
                    AVG(p.square_metres) as avg_size
                FROM Properties p
                LEFT JOIN Listings l ON p.property_id = l.property_id
                GROUP BY p.property_type
            """)
        ).fetchall()
        for row in data:
            cw.writerow(row)
        filename = f"property_report_{datetime.now().strftime('%Y%m%d')}.csv"

    else:
        return jsonify({'error': 'Invalid report type'}), 400

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = f"attachment; filename={filename}"
    output.headers["Content-type"] = "text/csv"
    return output


# ==================== API ROUTES ====================

@app.route('/api/search')
def api_search():
    """API endpoint for property search"""
    query = request.args.get('q', '')
    limit = request.args.get('limit', 10, type=int)

    if len(query) < 2:
        return jsonify([])

    results = Property.query.filter(
        db.or_(
            Property.address.contains(query),
            Property.city.contains(query),
            Property.description.contains(query)
        )
    ).limit(limit).all()

    return jsonify([{
        'id': p.property_id,
        'address': p.get_full_address(),
        'type': p.property_type,
        'price': float(p.get_current_listing().list_price) if p.get_current_listing() else 0,
        'sqm': p.square_metres,
        'bedrooms': p.bedrooms,
        'image': '/static/images/property-placeholder.jpg'
    } for p in results])


@app.route('/api/stats')
def api_stats():
    """API endpoint for dashboard statistics"""
    stats = {
        'total_properties': Property.query.count(),
        'active_listings': Listing.query.filter_by(status='Active').count(),
        'total_agents': Agent.query.filter_by(status='Active').count(),
        'total_clients': Client.query.count(),
        'recent_transactions': []
    }

    transactions = Transaction.query.order_by(Transaction.transaction_date.desc()).limit(5).all()
    for t in transactions:
        agent = Agent.query.get(t.agent_id)
        stats['recent_transactions'].append({
            'id': t.transaction_id,
            'price': float(t.sale_price),
            'date': t.transaction_date.strftime('%Y-%m-%d'),
            'agent': agent.full_name() if agent else 'Unknown'
        })

    return jsonify(stats)


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500


# ==================== MAIN ====================

if __name__ == '__main__':
    with app.app_context():
        # Only create tables if they don't exist
        db.create_all()
    app.run(debug=True)