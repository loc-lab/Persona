"""
Sample web application with security vulnerabilities for demonstration
"""
import os
import sqlite3
from flask import Flask, request, render_template_string
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)

# FIXED: Load credentials from environment variables instead of hardcoding
DATABASE_PASSWORD = os.getenv('DATABASE_PASSWORD')
API_KEY = os.getenv('API_KEY')
SECRET_KEY = os.getenv('SECRET_KEY')

# Validate that required environment variables are set
if not all([DATABASE_PASSWORD, API_KEY, SECRET_KEY]):
    raise ValueError("Missing required environment variables. Please check .env file.")

# SECURITY ISSUE 2: SQL Injection vulnerability
@app.route('/user')
def get_user():
    user_id = request.args.get('id')
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    # SQL injection vulnerability - user input directly in query
    query = "SELECT * FROM users WHERE id = " + user_id
    cursor.execute(query)
    user = cursor.fetchone()
    conn.close()
    return str(user)

# SECURITY ISSUE 3: XSS vulnerability
@app.route('/search')
def search():
    query = request.args.get('q', '')
    # XSS vulnerability - user input rendered without escaping
    template = f"<h1>Search results for: {query}</h1>"
    return render_template_string(template)

# SECURITY ISSUE 4: Insecure configuration
app.config['DEBUG'] = True
app.config['SECRET_KEY'] = SECRET_KEY

# SECURITY ISSUE 5: Command injection vulnerability
@app.route('/ping')
def ping():
    import os
    host = request.args.get('host', 'localhost')
    # Command injection - user input in system command
    result = os.system(f'ping -c 1 {host}')
    return f"Ping result: {result}"

if __name__ == '__main__':
    # SECURITY ISSUE 6: Running with host 0.0.0.0 in debug mode
    app.run(host='0.0.0.0', debug=True, port=5000)
