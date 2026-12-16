#!/usr/bin/env python
"""Django management commands for the admin panel, e.g.:

    python manage.py migrate           # create Django's own tables (users, sessions)
    python manage.py createsuperuser   # create your admin login
"""
import os
import sys

from dotenv import load_dotenv

if __name__ == "__main__":
    load_dotenv()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "admin_panel.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
