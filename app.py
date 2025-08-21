import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from dotenv import load_dotenv
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, TelField
from wtforms.validators import DataRequired, Email, Optional, Length

# Load environment variables from .env if present
load_dotenv()

app = Flask(__name__)

# --- Config ---
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "a-very-secret-key-that-should-be-changed")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("SQLALCHEMY_DATABASE_URI", "sqlite:///contacts.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Email config (env-driven)
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER", "localhost")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", "25"))
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "False").lower() == "true"
app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "False").lower() == "true"
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER")
app.config["MAIL_SUPPRESS_SEND"] = app.testing or os.getenv("MAIL_SUPPRESS_SEND", "False").lower() == "true"

db = SQLAlchemy(app)
mail = Mail(app)

# --- Forms (using Flask-WTF) ---
class ContactForm(FlaskForm):
    """Contact form definition."""
    first_name = StringField("First Name", validators=[Optional(), Length(max=100)])
    last_name = StringField("Last Name", validators=[Optional(), Length(max=100)])
    organization = StringField("Organization", validators=[Optional(), Length(max=150)])
    email = StringField("Email", validators=[DataRequired("Email is required."), Email(), Length(max=150)])
    phone = TelField("Phone", validators=[Optional(), Length(max=50)])
    message = TextAreaField("Message", validators=[DataRequired("Please add a short message."), Length(max=5000)])

# --- Model ---
class Contact(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    organization = db.Column(db.String(150))
    email = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(50))
    message = db.Column(db.Text, nullable=False)

    def __repr__(self):
        return f"<Contact {self.first_name} {self.last_name} ({self.email})>"

@app.route("/", methods=["GET"])
def home():
    """Renders the homepage with the contact form."""
    form = ContactForm()
    return render_template("index.html", form=form)

@app.route("/contact", methods=["POST"])
def contact():
    """Handles contact form submissions."""
    form = ContactForm()
    if form.validate_on_submit():
        # Data is valid, proceed to save and email
        new_contact = Contact(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            organization=form.organization.data,
            email=form.email.data,
            phone=form.phone.data,
            message=form.message.data,
        )
        db.session.add(new_contact)
        db.session.commit()

        # Send email notification
        email_sent = send_contact_email(new_contact)
        if email_sent:
            flash("Thanks! Your message was sent.", "success")
        else:
            flash("Your message was saved, but the email notification could not be sent. Please check server logs.", "warning")

        return redirect(url_for("home") + "#contact")
    else:
        # Form has validation errors
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"{error}", "error")
        return redirect(url_for("home") + "#contact")

def send_contact_email(contact_data):
    """Sends an email notification for a new contact. Returns True on success."""
    recipients = [e.strip() for e in os.getenv("MAIL_RECIPIENTS", "").split(",") if e.strip()]
    if not recipients or app.config["MAIL_SUPPRESS_SEND"]:
        return True

    try:
        subject = f"New Contact Form Submission from {contact_data.first_name}"
        body = (
            "A new contact form has been submitted:\n\n"
            f"Name: {contact_data.first_name} {contact_data.last_name}\n"
            f"Organization: {contact_data.organization}\n"
            f"Email: {contact_data.email}\n"
            f"Phone: {contact_data.phone}\n\n"
            f"Message:\n{contact_data.message}\n"
        )
        msg = Message(subject=subject, recipients=recipients, body=body)
        mail.send(msg)
        return True
    except Exception as e:
        # Don't fail the request if email fails, but log it.
        app.logger.error(f"Email sending failed for contact ID {contact_data.id}: {e}")
        return False

@app.cli.command("init-db")
def init_db_command():
    """Creates the database tables."""
    db.create_all()
    print("Initialized the database.")

if __name__ == "__main__":
    app.run(debug=True)