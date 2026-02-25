import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd, get_portfolio

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    user_id = session["user_id"]
    # Welcome Username
    username = db.execute("SELECT username FROM users WHERE id = ?", user_id)[0]["username"]
    # getting portfolio
    portfolio = get_portfolio(db, user_id)
    # balance/ cash
    balance = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]

    # grand total
    grand_total = balance + sum(stock["stock_value"] for stock in portfolio)

    return render_template("index.html", username=username, portfolio=portfolio, balance=balance, grand_total=grand_total)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    user_id = session["user_id"]
    username = db.execute("SELECT username FROM users WHERE id = ?", user_id)[0]["username"]
    if request.method == "POST":
        # validate symbol and shares
        if not request.form.get("symbol") or not request.form.get("shares"):
            return apology("Must fill both Fields", 400)
        elif lookup(request.form.get("symbol")) == None:
            return apology("Symbol Search Failed", 400)
        elif not request.form.get("shares").isdigit():
            return apology("Invalid Shares Entry", 400)

        # variables after input validation
        # special thank you to cs50 duck db.execute return a list of dict always.

        balance = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
        stock_price = lookup(request.form.get("symbol"))["price"]
        share_count = int(request.form.get("shares"))
        if int(request.form.get("shares")) < 0:
            return apology("Invalid Shares Entry", 400)
        elif (stock_price * share_count) > balance:
            return apology("Insufficient Balance", 400)
        # recording the transaction in db
        db.execute("INSERT INTO transactions (user_id, symbol, share_count, price) VALUES (?,?,?,?)",
                   session["user_id"], request.form.get("symbol").upper(), share_count, stock_price)
        balance -= stock_price * share_count
        # updating user cash balance
        db.execute("UPDATE users SET cash = ? WHERE id = ?", balance, user_id)
        flash("Successful Transaction")
        return redirect("/")

    else:
        return render_template("buy.html", username=username)


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    user_id = session["user_id"]
    username = db.execute("SELECT username FROM users WHERE id = ?", user_id)[0]["username"]
    history = db.execute(
        "SELECT symbol, share_count, price, time FROM transactions where user_id = ?", user_id)

    return render_template("history.html", history=history, username=username)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        flash("Log In Success")
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    # if user looking up a symbol
    if request.method == "POST":
        results = lookup(request.form.get("symbol"))
        if results == None:
            return apology("No Quote Results", 400)
        else:
            # return 3 dictionaries name, price, symbol
            return render_template("quoted.html", results=[results])
    else:
        return render_template("quote.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    # Forget any user_id
    session.clear()
    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 400)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 400)
        # Ensure password is a match
        elif not request.form.get("password") == request.form.get("confirmation"):
            return apology("password must match", 400)
        # hash password
        password = request.form.get("password")
        password = generate_password_hash(password)
        # try register username
        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?,?)",
                       request.form.get("username"), password)
        except ValueError:
            return apology("Username Already Exists", 400)

        # redirect to login
        flash("Successful Registration")
        return redirect("/login")

    return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    user_id = session["user_id"]
    username = db.execute("SELECT username FROM users WHERE id = ?", user_id)[0]["username"]
    balance = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
    portfolio = get_portfolio(db, user_id)

    if request.method == "POST":
        if not request.form.get("symbol") or not request.form.get("shares"):
            return apology("Must fill both Fields", 400)
        sell_shares = request.form.get("shares")
        if not sell_shares.isdigit() or int(sell_shares) <= 0:
            return apology("Invalid Shares Entry", 400)
        # shares <= owned shares
        symbol = request.form.get("symbol").upper()
        sell_shares = int(sell_shares)
        # baseline variables
        owned_shares = 0
        stock_price = None
        # finding the symbol dict from portfolio list
        for stock in portfolio:
            if stock["symbol"] == symbol:
                owned_shares = stock["share_count"]
                stock_price = stock["price"]
                break
        if sell_shares > owned_shares:
            return apology("Insufficient Shares", 400)
        else:
            db.execute("INSERT INTO transactions (user_id, symbol, share_count, price) VALUES (?,?,?,?)",
                       user_id, symbol, -1 * sell_shares, stock_price)
            balance += stock_price * sell_shares
            # updating user cash balance
            db.execute("UPDATE users SET cash = ? WHERE id = ?", balance, user_id)
            flash("Sold !")
            return redirect("/")

    else:
        return render_template("sell.html", portfolio=portfolio, username=username)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]
    username = db.execute("SELECT username FROM users WHERE id = ?", user_id)[0]["username"]
    if request.method == "POST":
        # action branching
        action = request.form.get("action")
        if action == "password":
            # Ensure all fields are submitted
            if not request.form.get("old_password") or not request.form.get("password") or not request.form.get("confirmation"):
                return apology("All fields must be filled", 400)
            # check old password in db
            old_password = db.execute("SELECT hash FROM users where id = ?", user_id)[0]["hash"]
            if not check_password_hash(old_password, request.form.get("old_password")):
                return apology("Invalid Password", 400)
            # Ensure password is a match
            elif not request.form.get("password") == request.form.get("confirmation"):
                return apology("Password must match", 400)
            # hash password
            password = request.form.get("password")
            password = generate_password_hash(password)
            db.execute("UPDATE users SET hash = ? WHERE id = ?", password, user_id)
            flash("Password Updated")
            return redirect("/")
        elif action == "topup":
            amount = request.form.get("top_up")
            if not amount or not amount.isdigit() or int(amount) <= 0:
                return apology("Invalid Top Up", 400)
            balance = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]
            balance += int(amount)
            db.execute("UPDATE users SET  cash = ? WHERE id = ?", balance, user_id)
            flash("Top Up Successful!")
            return redirect("/")
        else:
            return apology("Invalid Request", 400)
    else:
        return render_template("profile.html", username=username)
