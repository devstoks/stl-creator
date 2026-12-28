"""Ponto de entrada do executável (PyInstaller). Em desenvolvimento use: python run_app.py"""
import logging
import os
import sys

from app.launcher import principal

if __name__ == "__main__":
    try:
        principal()
    except KeyboardInterrupt:
        pass
    except Exception as e:  # mensagem útil em vez de o programa sumir sem explicação
        logging.getLogger("b3d").exception("Erro ao iniciar")
        print("\nErro ao iniciar:", e)
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, f"Erro ao iniciar:\n{e}", "Biscuit 3D Studio", 0x10)
        sys.exit(1)
