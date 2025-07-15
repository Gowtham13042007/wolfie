from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField,SelectField,TextAreaField,HiddenField
from wtforms.validators import DataRequired, Email, Length, EqualTo



class SignIn(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(message="Invalid Email Address")])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    signinbutton = SubmitField('Sign In')

class SignUp(FlaskForm):
    first_name = StringField("First Name", validators=[DataRequired()])
    last_name = StringField("Last Name", validators=[DataRequired()])
    email = StringField("Email", validators=[DataRequired(), Email(message="Invalid Email Address")])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, message="Password must be at least 8 characters.")])
    confirm_password = PasswordField("Confirm Password", validators=[DataRequired(), EqualTo("password")])
    otp = StringField("OTP")
    submit = SubmitField("Sign Up")

class FeedBack(FlaskForm):
    name = StringField("Name", validators=[DataRequired()])
    email = StringField("Email", validators=[DataRequired(), Email(message="Invalid Email Address")])
    rating = SelectField("Rating", choices=[
        ('5', '★★★★★'),
        ('4', '★★★★'),
        ('3', '★★★'),
        ('2', '★★'),
        ('1', '★')
    ], validators=[DataRequired()])
    feedback = TextAreaField("Your Feedback", validators=[DataRequired()])
    submit = SubmitField('Submit Feedback')

class ValidatorForm(FlaskForm):
    textbox = TextAreaField("Describe your Idea to Wolfie AI...", validators=[DataRequired()],render_kw={
            "class": "form-control futuristic-input",
            "rows": "5",
            "placeholder": "Describe your vision to Wolfie AI..."
        })
    reportlength = SelectField(
        'Report Length',
        choices=[('', '📏 Select report length'),('300', '300 Words'), ('500', '500 Words'), ('700', '700 Words')],
        validators=[DataRequired()]
    )
    validate = SubmitField('Validate', render_kw={"class": "btn btn-primary btn-lg rounded-pill"})

class FollowUpForm(FlaskForm):
    selected_question = SubmitField("Selected Question")
    answer_text = TextAreaField("Answer")
    download = SubmitField("Download")
    another_validator = SubmitField("Another Validator")

class EmailForm(FlaskForm):
    email=StringField("Email",validators=[DataRequired(),Email(message="Invalid Email Address")])
    submit = SubmitField("Send OTP")

class Otp(FlaskForm):
    otp=StringField("OTP",validators=[DataRequired()])
    submit=SubmitField("submit")

class ForgotPassword(FlaskForm):
    new_password=PasswordField("New Password",validators=[DataRequired()])
    confirm_password=PasswordField("Confirm Password",validators=[DataRequired(),EqualTo('new_password', message="Passwords must match.")])
    reset=SubmitField("Reset Password")

