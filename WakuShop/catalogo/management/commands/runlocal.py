import os
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection
from ordenes.models import Inventario, Orden, OrdenItem, Movimiento

class Command(BaseCommand):
    help = "MODO EMERGENCIA: corre WakuShop sin AWS (SQLite + Mongo y Redis simulados en memoria)"
    def add_arguments(self, p): p.add_argument("addrport", nargs="?", default="127.0.0.1:8000")
    def handle(self, *a, addrport, **k):
        connection.close()
        if os.path.exists("local.sqlite3"): os.remove("local.sqlite3")
        with connection.schema_editor() as se:
            for m in (Inventario, Orden, OrdenItem, Movimiento): se.create_model(m)
        call_command("preparar", anime=True)
        self.stdout.write(self.style.WARNING("MODO EMERGENCIA: datos de mentira que se borran al apagar."))
        call_command("runserver", addrport, use_reloader=False)
