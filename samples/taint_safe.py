"""Sample: Python code with sanitized flows that AST taint analysis must not flag."""

import sqlite3
import subprocess

import requests

ALLOWED_FILES = {"report": "reports/summary.txt"}
ALLOWED_HOSTS = {"status": "https://status.example.com/health"}


def run_command(request):
    count = int(request.args.get("count", 1))
    return subprocess.run(["echo", str(count)], shell=False, check=False)


def find_user(request):
    name = request.args.get("name")
    conn = sqlite3.connect("app.db")
    return conn.execute("SELECT * FROM users WHERE name = ?", (name,))


def fetch_status(request):
    key = request.args.get("key")
    chosen = ALLOWED_HOSTS[key]
    return requests.get(chosen)


def read_report(request):
    key = request.args.get("key")
    path = ALLOWED_FILES[key]
    with open(path) as handle:
        return handle.read()
