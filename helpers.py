import requests

from flask import redirect, render_template, session
from functools import wraps



def apology(message, code=400):
    """Render message as an apology to user."""

    def escape(s):
        """
        Escape special characters.

        https://github.com/jacebrowning/memegen#special-characters
        """
        for old, new in [
            ("-", "--"),
            (" ", "-"),
            ("_", "__"),
            ("?", "~q"),
            ("%", "~p"),
            ("#", "~h"),
            ("/", "~s"),
            ('"', "''"),
        ]:
            s = s.replace(old, new)
        return s

    return render_template("apology.html", top=code, bottom=escape(message)), code


def login_required(f):
    """
    Decorate routes to require login.

    https://flask.palletsprojects.com/en/latest/patterns/viewdecorators/
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)

    return decorated_function


def lookup(symbol):
    """Look up quote for symbol."""
    url = f"https://finance.cs50.io/quote?symbol={symbol.upper()}"
    try:
        response = requests.get(url)
        response.raise_for_status()  # Raise an error for HTTP error responses
        quote_data = response.json()
        return {
            "name": quote_data["companyName"],
            "price": quote_data["latestPrice"],
            "symbol": symbol.upper()
        }
    except requests.RequestException as e:
        print(f"Request error: {e}")
    except (KeyError, ValueError) as e:
        print(f"Data parsing error: {e}")
    return None


def usd(value):
    """Format value as USD."""
    return f"${value:,.2f}"

# moving portfolio here so it can be accessed by all routes like lookup
def get_portfolio(db,user_id):
    """Calculate portfolio of stocks per user"""
    # Stock symbols list and total shares owned
    profile = db.execute("SELECT symbol, SUM (share_count) AS total_shares FROM transactions WHERE user_id = ? GROUP BY symbol", user_id)


    # cerate an empty list of dicts that will be passed in jinja
    portfolio = []
    # get the current price for each symbol and calculate value
    for row in profile:
        stock_name = row ["symbol"]
        shares = row ["total_shares"]
        # excluding zero shares
        if shares <= 0:
            continue
        quote = lookup(stock_name)
        current_price = quote["price"]
        stocks_value = shares * current_price
        portfolio.append({"symbol": stock_name, "share_count" : shares, "price" : current_price, "stock_value" : stocks_value})

    return portfolio
