# ============================================
# EVENT REGISTRATION SYSTEM - Complete Code
# ============================================

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

# Create the Flask app
app = Flask(__name__)

# Set a secret key for session management and flash messages
app.secret_key = 'your-secret-key-here-change-this'

# Set up the database
# Using SQLite - easy and doesn't need extra setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///events.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
# Force database creation when app starts
with app.app_context():
    db.create_all()
    print("✅ Database tables created successfully!")

# ============================================
# DATABASE MODELS
# ============================================

class Event(db.Model):
    """Model for storing event information"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    date = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    max_participants = db.Column(db.Integer, default=50)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship: One event can have many registrations
    registrations = db.relationship('Registration', backref='event', lazy=True)

    def __repr__(self):
        return f'<Event {self.name}>'

    def registered_count(self):
        """Count how many people are registered for this event"""
        return Registration.query.filter_by(event_id=self.id).count()

    def is_full(self):
        """Check if the event is full"""
        return self.registered_count() >= self.max_participants


class Registration(db.Model):
    """Model for storing event registrations"""
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    attendee_name = db.Column(db.String(100), nullable=False)
    attendee_email = db.Column(db.String(100), nullable=False)
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    print("✅ Database ready!")

# ============================================
# ROUTES - Page URLs
# ============================================

@app.route('/')
def home():
    """Homepage - Show upcoming events"""
    # Get all events, ordered by date
    events = Event.query.order_by(Event.date).all()
    return render_template('index.html', events=events)


@app.route('/events')
def events_list():
    """List all events"""
    events = Event.query.order_by(Event.date).all()
    return render_template('events.html', events=events)


@app.route('/event/<int:event_id>')
def event_detail(event_id):
    """Show event details and registration form"""
    event = Event.query.get_or_404(event_id)
    return render_template('event_detail.html', event=event)


@app.route('/register/<int:event_id>', methods=['GET', 'POST'])
def register_for_event(event_id):
    """Register a user for an event"""
    event = Event.query.get_or_404(event_id)

    # Check if event is full
    if event.is_full():
        flash('Sorry, this event is full!', 'danger')
        return redirect(url_for('event_detail', event_id=event_id))

    if request.method == 'POST':
        # Get form data
        name = request.form.get('name')
        email = request.form.get('email')

        # Validate input
        if not name or not email:
            flash('Please fill in all fields', 'danger')
            return render_template('event_detail.html', event=event)

        # Check if already registered
        existing = Registration.query.filter_by(
            event_id=event_id,
            attendee_email=email
        ).first()

        if existing:
            flash('You are already registered for this event!', 'warning')
            return redirect(url_for('event_detail', event_id=event_id))

        # Create new registration
        registration = Registration(
            event_id=event_id,
            attendee_name=name,
            attendee_email=email
        )

        db.session.add(registration)
        db.session.commit()

        flash(f'✅ Successfully registered for {event.name}!', 'success')
        return redirect(url_for('event_detail', event_id=event_id))

    return render_template('event_detail.html', event=event)


@app.route('/my-registrations')
def my_registrations():
    """Show all registrations (for demo, we show all)"""
    # In a real app, you'd filter by user session
    registrations = Registration.query.order_by(Registration.registered_at.desc()).all()
    return render_template('my_registrations.html', registrations=registrations)


@app.route('/cancel/<int:registration_id>', methods=['POST'])
def cancel_registration(registration_id):
    """Cancel a registration"""
    registration = Registration.query.get_or_404(registration_id)
    event_name = registration.event.name

    db.session.delete(registration)
    db.session.commit()

    flash(f'Cancelled registration for {event_name}', 'info')
    return redirect(url_for('my_registrations'))


# ============================================
# ADMIN ROUTES - For event management
# ============================================

@app.route('/admin')
def admin_dashboard():
    """Admin dashboard - Show all events and stats"""
    events = Event.query.order_by(Event.date).all()
    return render_template('admin_dashboard.html', events=events)


@app.route('/admin/event/new', methods=['GET', 'POST'])
def admin_create_event():
    """Admin: Create a new event"""
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        location = request.form.get('location')
        date_str = request.form.get('date')
        max_participants = request.form.get('max_participants', 50)

        if not all([name, location, date_str]):
            flash('Please fill in all required fields', 'danger')
            return render_template('admin_event_form.html')

        try:
            # Parse date string to datetime
            event_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        except:
            flash('Invalid date format', 'danger')
            return render_template('admin_event_form.html')

        event = Event(
            name=name,
            description=description,
            location=location,
            date=event_date,
            max_participants=int(max_participants)
        )

        db.session.add(event)
        db.session.commit()

        flash(f'✅ Event "{name}" created successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin_event_form.html')


@app.route('/admin/event/<int:event_id>/delete', methods=['POST'])
def admin_delete_event(event_id):
    """Admin: Delete an event and all its registrations"""
    event = Event.query.get_or_404(event_id)
    event_name = event.name

    # Delete all registrations first (due to foreign key constraint)
    for reg in event.registrations:
        db.session.delete(reg)

    db.session.delete(event)
    db.session.commit()

    flash(f'Event "{event_name}" and all registrations deleted', 'info')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/event/<int:event_id>/registrations')
def admin_event_registrations(event_id):
    """Admin: View all registrations for an event"""
    event = Event.query.get_or_404(event_id)
    registrations = Registration.query.filter_by(event_id=event_id).all()
    return render_template('admin_registrations.html', event=event, registrations=registrations)

    with app.app_context():
        db.create_all()  # Create database tables if they don't exist

        # Add some sample events if none exist
        if Event.query.count() == 0:
            print("📝 Adding sample events...")
            sample_events = [
                Event(
                    name='Python Workshop for Beginners',
                    description='Learn Python programming from scratch. No prior experience needed!',
                    location='Tech Hub, Room 101',
                    date=datetime(2025, 1, 15, 14, 0),
                    max_participants=30
                ),
                Event(
                    name='Web Development Hackathon',
                    description='Build a web app in 24 hours! Teams of 3-4 people.',
                    location='Innovation Center, Main Hall',
                    date=datetime(2025, 2, 1, 9, 0),
                    max_participants=50
                ),
                Event(
                    name='Data Science Seminar',
                    description='Introduction to data science and machine learning concepts.',
                    location='Conference Room A',
                    date=datetime(2025, 3, 10, 10, 0),
                    max_participants=40
                ),
            ]
            for event in sample_events:
                db.session.add(event)
            db.session.commit()
            print("✅ Sample events added!")

if __name__=='__main__':
    app.run(debug=True)