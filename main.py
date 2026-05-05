from ui import AppUI
from license_manager import realizar_login

if __name__ == "__main__":
    resultado_login = realizar_login()

    if not resultado_login:
        exit()

    app = AppUI(resultado_login)
    app.mainloop()
