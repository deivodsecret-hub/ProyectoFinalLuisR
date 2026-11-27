import os, sys
if __name__ == "__main__":
    if "runlocal" in sys.argv:  # modo emergencia: sin AWS
        os.environ["MODO_LOCAL"] = "1"; os.environ["DEBUG"] = "1"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tienda.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
