import os
import sys
import re
from datetime import datetime, timezone
import tkinter as tk

import ntplib
import win32com.client
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# ================= CONFIGURAÇÕES =================

SPREADSHEET_ID = "1pV57MJT0TLAZzptsMtqJkqjfbAV01IQ8VWKrCof3gwQ"
RANGE_NAME = "WPP!A:I"
EMAIL_REGEX = r"^[\w\.-]+@[\w\.-]+\.\w+$"

CRED_JSON = os.path.join(
    os.path.dirname(__file__),
    "credenciais",
    "wppeasy-444618-82b9125830a8.json",
)


# ================= GOOGLE SHEETS =================


def acessar_google_sheets():
    creds = Credentials.from_service_account_file(
        CRED_JSON,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return build("sheets", "v4", credentials=creds)


# ================= HARDWARE =================


def get_machine_uuid():
    try:
        wmi = win32com.client.Dispatch("WbemScripting.SWbemLocator")
        service = wmi.ConnectServer(".", "root\\cimv2")
        for item in service.ExecQuery("Select UUID from Win32_ComputerSystemProduct"):
            return item.UUID
    except Exception:
        return "UNKNOWN"


# ================= DATA SEGURA =================


def data_ntp():
    c = ntplib.NTPClient()
    r = c.request("pool.ntp.org", version=3)
    return datetime.fromtimestamp(r.tx_time, timezone.utc)


def verificar_validade(validade_str):
    validade = datetime.strptime(validade_str.strip(), "%Y-%m-%d").replace(
        tzinfo=timezone.utc
    )
    return validade >= data_ntp()


# ================= LOGIN =================


def realizar_login():
    root = tk.Tk()
    root.withdraw()  # 🔥 evita o "pulo" da janela
    root.title("Organizador de XML - Tela de Login")
    root.geometry("420x420")
    root.resizable(False, False)
    root.configure(bg="#0F172A")
    root.iconbitmap("./assets/images/ico.ico")

    licenca = None

    # Centralizar
    root.update_idletasks()
    w, h = 420, 440
    x = (root.winfo_screenwidth() // 2) - (w // 2)
    y = (root.winfo_screenheight() // 2) - (h // 2)
    root.geometry(f"{w}x{h}+{x}+{y}")

    # ================= UI =================

    container = tk.Frame(root, bg="#0F172A")
    container.pack(expand=True)

    # -------- LOGO --------
    logo_img = tk.PhotoImage(file="./assets/images/logo.png")
    root.logo_img = logo_img  # mantém referência

    tk.Label(
        container,
        image=logo_img,
        bg="#0F172A",
    ).pack(pady=(10, 5))

    # -------- TÍTULOS --------
    tk.Label(
        container,
        text="Organizador de XML",
        fg="white",
        bg="#0F172A",
        font=("Segoe UI", 20, "bold"),
    ).pack(pady=(5, 5))

    tk.Label(
        container,
        text="Faça login para continuar",
        fg="#94A3B8",
        bg="#0F172A",
        font=("Segoe UI", 10),
    ).pack(pady=(0, 20))

    # -------- INPUTS --------
    def input_box():
        f = tk.Frame(container, bg="#1E293B")
        f.pack(fill="x", padx=40, pady=8)
        e = tk.Entry(
            f,
            bg="#1E293B",
            fg="white",
            insertbackground="white",
            bd=0,
            font=("Segoe UI", 11),
        )
        e.pack(fill="x", ipady=10, padx=10)
        return f, e

    email_frame, email_entry = input_box()

    senha_frame = tk.Frame(container, bg="#1E293B")
    senha_frame.pack(fill="x", padx=40, pady=8)

    senha_entry = tk.Entry(
        senha_frame,
        bg="#1E293B",
        fg="white",
        insertbackground="white",
        bd=0,
        font=("Segoe UI", 11),
        show="*",
    )
    senha_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(10, 0))

    mostrar = tk.BooleanVar(value=False)

    def toggle_senha():
        mostrar.set(not mostrar.get())
        senha_entry.config(show="" if mostrar.get() else "*")
        btn_eye.config(text="🙈" if mostrar.get() else "👁")

    btn_eye = tk.Button(
        senha_frame,
        text="👁",
        command=toggle_senha,
        bg="#1E293B",
        fg="#94A3B8",
        bd=0,
        cursor="hand2",
        font=("Segoe UI", 11),
    )
    btn_eye.pack(side="right", padx=10)

    # -------- ERRO --------
    lbl_erro = tk.Label(
        container,
        text="",
        fg="#F87171",
        bg="#0F172A",
        font=("Segoe UI", 9),
    )
    lbl_erro.pack(pady=(5, 0))

    def erro(msg, campo=None):
        lbl_erro.config(text=msg)
        if campo:
            campo.config(bg="#7F1D1D")

    def limpar_erros():
        lbl_erro.config(text="")
        email_frame.config(bg="#1E293B")
        senha_frame.config(bg="#1E293B")

    # -------- LOGIN --------
    def entrar(event=None):
        nonlocal licenca
        limpar_erros()

        email = email_entry.get().strip().lower()
        senha = senha_entry.get().strip()

        if not re.match(EMAIL_REGEX, email):
            erro("E-mail inválido.", email_frame)
            return

        try:
            sheet = acessar_google_sheets().spreadsheets()
            rows = (
                sheet.values()
                .get(spreadsheetId=SPREADSHEET_ID, range=RANGE_NAME)
                .execute()
                .get("values", [])
            )
        except Exception:
            erro("Falha ao conectar ao servidor.")
            return

        for idx, row in enumerate(rows):
            while len(row) < 9:
                row.append("")

            if row[0].lower() != email:
                continue

            if row[1] != senha:
                erro("Senha incorreta.", senha_frame)
                return

            uuid_pc = get_machine_uuid()

            if row[2] and row[2] != uuid_pc:
                erro("Licença já usada em outro computador.")
                return

            if not row[2]:
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"WPP!C{idx + 1}",
                    valueInputOption="RAW",
                    body={"values": [[uuid_pc]]},
                ).execute()

            if not verificar_validade(row[4]):
                erro("Licença expirada.")
                return

            tipo = "FULL" if row[7] == "Assinatura Paga" else "TESTE"
            licenca = (tipo, row[4])
            root.destroy()
            return

        erro("E-mail não encontrado.")

    # -------- BOTÃO --------
    btn = tk.Button(
        container,
        text="Entrar",
        command=entrar,
        bg="#1D4ED8",
        fg="white",
        font=("Segoe UI", 11, "bold"),
        bd=0,
        height=2,
        cursor="hand2",
    )
    btn.pack(fill="x", padx=40, pady=(10, 25))

    root.bind("<Return>", entrar)
    email_entry.focus()

    root.deiconify()
    root.mainloop()

    return licenca
