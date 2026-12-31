"""Fixtures for AST taint-lite analysis: sanitized or constant flows only."""

import sqlite3
import subprocess

import requests

ALLOWED_URLS = {"home": "https://example.com/home"}
ALLOWED_FILES = {"report": "reports/summary.txt"}


def run_command(request):
    count = int(request.args.get("count", 1))
    return subprocess.run(["echo", str(count)], shell=False, check=False)


def lookup_user(request):
    name = request.args.get("name")
    conn = sqlite3.connect("app.db")
    return conn.execute("SELECT * FROM users WHERE name = ?", (name,))


def fetch_url(request):
    key = request.args.get("key")
    chosen = ALLOWED_URLS[key]
    return requests.get(chosen)


def read_report(request):
    key = request.args.get("key")
    path = ALLOWED_FILES[key]
    with open(path) as handle:
        return handle.read()


def render_page():
    from flask import render_template_string

    return render_template_string("<p>Hello</p>")
