"""Fixtures for AST taint-lite analysis: deliberate source -> sink flows."""

import os
import sqlite3

import requests


def run_command(request):
    cmd = request.args.get("cmd")
    return os.system(cmd)


def lookup_user(request):
    name = request.args.get("name")
    query = f"SELECT * FROM users WHERE name = '{name}'"
    conn = sqlite3.connect("app.db")
    return conn.execute(query)


def fetch_url(request):
    target = request.args.get("url")
    return requests.get(target)


def read_report(request):
    path = request.args.get("path")
    with open(path) as handle:
        return handle.read()


def evaluate(request):
    expr = request.args.get("expr")
    return eval(expr)


def render_page(request):
    from flask import render_template_string

    tpl = request.args.get("tpl")
    return render_template_string(tpl)
