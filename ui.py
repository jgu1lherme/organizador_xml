import os
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import defaultdict
from datetime import datetime

import pystray
from PIL import Image

from processor import XMLParser, processar_xml
from watcher import FolderWatcher
from config_manager import load_config, save_config, set_autostart_registry


# =====================================================
# APP UI
# =====================================================
class AppUI(tk.Tk):
    def __init__(self, licenca_info):
        super().__init__()

        # ---------------- CONFIG GERAL ----------------
        self.iconbitmap("./assets/images/ico.ico")
        self.title("Organizador de XML")
        self.geometry("1100x650")
        self.configure(bg="#0F172A")
        self.resizable(False, False)

        self.licenca, self.data_expiracao = licenca_info
        self.config_data = load_config()
        self.watcher = None
        self.icon = None
        self.is_quitting = False
        self.cnpj_valido_flag = False

        self.protocol("WM_DELETE_WINDOW", self.hide_window)

        # ---------------- CONTAINER PRINCIPAL ----------------
        self.main = tk.Frame(self, bg="#0F172A")
        self.main.pack(fill="both", expand=True)

        # ---------------- LAYOUT BASE ----------------
        self._criar_sidebar()
        self._criar_conteudo()
        self._criar_barra_status()
        self._setup_tray_icon()
        self._desativar_botoes()
        self.btn_manual.indicador.pack(side="left", fill="y")
        self.btn_manual.label.config(bg="#1E293B", fg="white")

        if self.licenca == "FULL" and self.config_data.get("auto_start_watcher"):
            if self.config_data.get("watcher_origem") and self.config_data.get(
                "watcher_destino"
            ):
                self.after(1000, self.start_watcher)

    # =====================================================
    # SIDEBAR
    # =====================================================
    def _criar_sidebar(self):
        self.sidebar = tk.Frame(self.main, bg="#020617", width=230)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # LOGO
        try:
            self.logo_img = tk.PhotoImage(file=".assets/images/logo.png")
            tk.Label(self.sidebar, image=self.logo_img, bg="#020617").pack(
                pady=(20, 10)
            )
        except:
            tk.Label(self.sidebar, text="LOGO", bg="#020617", fg="white").pack(pady=20)

        tk.Frame(self.sidebar, bg="#1E293B", height=1).pack(fill="x", padx=20, pady=10)

        self.btn_manual = self._btn_sidebar("Organização Manual", self.show_manual)
        self.btn_auto = self._btn_sidebar("Automático (FULL)", self.show_auto)

        self.btn_manual.pack(fill="x", padx=15, pady=5)
        self.btn_auto.pack(fill="x", padx=15, pady=5)

    def _desativar_botoes(self):
        for btn in (self.btn_manual, self.btn_auto):
            btn.indicador.pack_forget()
            btn.label.config(bg="#020617", fg="#CBD5F5")

    def _btn_sidebar(self, text, cmd):
        btn = tk.Frame(self.sidebar, bg="#020617")

        indicador = tk.Frame(btn, bg="#2563EB", width=230)
        indicador.pack(side="left", fill="y")
        indicador.pack_forget()

        label = tk.Label(
            btn,
            text=text,
            bg="#020617",
            fg="#CBD5F5",
            font=("Segoe UI", 11),
            anchor="w",
            padx=20,
            pady=12,
        )
        label.pack(fill="x", expand=True)

        def on_enter(e):
            if indicador.winfo_ismapped() is False:
                label.config(bg="#111827")

        def on_leave(e):
            if indicador.winfo_ismapped() is False:
                label.config(bg="#020617")

        def on_click(e):
            self._desativar_botoes()
            indicador.pack(side="left", fill="y")
            label.config(bg="#1E293B", fg="white")
            cmd()

        label.bind("<Enter>", on_enter)
        label.bind("<Leave>", on_leave)
        label.bind("<Button-1>", on_click)

        btn.indicador = indicador
        btn.label = label
        return btn

    # =====================================================
    # CONTEÚDO
    # =====================================================
    def _criar_conteudo(self):
        self.content = tk.Frame(self.main, bg="#0F172A")
        self.content.pack(side="left", fill="both", expand=True)

        self.frame_manual = self._tela_manual()
        self.frame_auto = self._tela_auto()

        self.show_manual()

    def limpar_tela(self):
        for w in self.content.winfo_children():
            w.pack_forget()

    def show_manual(self):
        self.limpar_tela()
        self.frame_manual.pack(fill="both", expand=True, padx=20, pady=20)

    def show_auto(self):
        self.limpar_tela()
        self.frame_auto.pack(fill="both", expand=True, padx=30, pady=30)

    # =====================================================
    # TELA MANUAL
    # =====================================================
    def _tela_manual(self):
        frame = tk.Frame(self.content, bg="#111827")

        def label(txt):
            return tk.Label(
                frame, text=txt, bg="#111827", fg="#E5E7EB", font=("Segoe UI", 10)
            )

        def entry(var=None):
            return tk.Entry(
                frame,
                textvariable=var,
                bg="#020617",
                fg="white",
                insertbackground="white",
                relief="flat",
                font=("Segoe UI", 10),
            )

        self.var_origem = tk.StringVar()
        self.var_destino = tk.StringVar()
        self.var_cnpj = tk.StringVar()

        # Monitorar mudanças no CNPJ
        self.var_cnpj.trace_add("write", self.on_cnpj_change)

        label("Pasta de Origem").pack(anchor="w")
        entry(self.var_origem).pack(fill="x", pady=5)
        tk.Button(frame, text="Selecionar", command=self.sel_origem).pack(anchor="e")

        label("Pasta de Destino").pack(anchor="w", pady=(15, 0))
        entry(self.var_destino).pack(fill="x", pady=5)
        tk.Button(frame, text="Selecionar", command=self.sel_destino).pack(anchor="e")

        label("CNPJ (somente versão TESTE)").pack(anchor="w", pady=(15, 0))
        self.entry_cnpj = entry(self.var_cnpj)
        self.entry_cnpj.pack(fill="x", pady=5)

        # Label de Feedback (Empresa Encontrada)
        self.lbl_empresa = tk.Label(
            frame,
            text="",
            bg="#111827",
            fg="#94A3B8",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.lbl_empresa.pack(fill="x", pady=(2, 0))

        self.progress = ttk.Progressbar(frame)
        self.progress.pack(fill="x", pady=20)

        tk.Button(
            frame,
            text="ORGANIZAR XMLs",
            command=self.processar_manual,
            bg="#2563EB",
            fg="white",
            relief="flat",
            height=2,
            font=("Segoe UI", 11, "bold"),
        ).pack(fill="x")

        return frame

    # ---------------- LÓGICA DE VALIDAÇÃO CNPJ ----------------
    def marcar_cnpj_invalido(self):
        self.entry_cnpj.config(bg="#450A0A")  # Vermelho escuro
        self.lbl_empresa.config(
            text="CNPJ não encontrado nos arquivos ou inválido.", fg="#EF4444"
        )
        self.cnpj_valido_flag = False

    def marcar_cnpj_valido(self, nome_empresa=""):
        self.entry_cnpj.config(bg="#020617")  # Cor original
        if nome_empresa:
            self.lbl_empresa.config(
                text=f"✓ Empresa identificada: {nome_empresa}", fg="#22C55E"
            )
        else:
            self.lbl_empresa.config(text="")
        self.cnpj_valido_flag = True

    def on_cnpj_change(self, *args):
        """
        Monitora a digitação do CNPJ e valida nos XMLs em tempo real.
        Funciona tanto na versão TESTE quanto na FULL para feedback visual.
        """
        cnpj = re.sub(r"\D", "", self.var_cnpj.get())
        origem = self.var_origem.get()

        self.cnpj_valido_flag = False
        self.cnpj_existe_nos_arquivos = False

        if not cnpj:
            self.entry_cnpj.config(bg="#020617")
            self.lbl_empresa.config(text="")
            return

        if not origem or not os.path.exists(origem):
            self.entry_cnpj.config(bg="#020617")
            self.lbl_empresa.config(
                text="Selecione a pasta de origem para validar.", fg="#EAB308"
            )
            return

        # Enquanto o usuário ainda está digitando (menos de 14 dígitos)
        if len(cnpj) < 14:
            self.entry_cnpj.config(bg="#020617")
            self.lbl_empresa.config(text="Digitando...", fg="#94A3B8")
            return

        # Validação real: Busca o CNPJ nos primeiros arquivos da pasta
        empresas = set()
        try:
            arquivos = [f for f in os.listdir(origem) if f.lower().endswith(".xml")]

            # Scan rápido (limita a 50 arquivos para não travar a UI)
            for arq in arquivos[:50]:
                dados, erro = XMLParser.extrair_dados(os.path.join(origem, arq))
                if erro or not dados:
                    continue

                cnpj_xml = re.sub(r"\D", "", dados.get("emit_cnpj", ""))
                if cnpj_xml == cnpj:
                    empresas.add(dados.get("emit_nome", "Empresa Desconhecida"))
        except Exception:
            pass

        # === RESULTADO VISUAL ===
        if empresas:
            nome_empresa = list(empresas)[0]
            self.entry_cnpj.config(bg="#022C22")  # Verde escuro (Sucesso)
            self.lbl_empresa.config(
                text=f"✓ Empresa identificada: {nome_empresa}", fg="#22C55E"
            )
            self.cnpj_valido_flag = True
            self.cnpj_existe_nos_arquivos = True
        else:
            # CNPJ completo, mas não encontrado ou inválido
            self.entry_cnpj.config(bg="#450A0A")  # Vermelho escuro (Erro)
            self.lbl_empresa.config(
                text="CNPJ não localizado nos XMLs desta pasta.", fg="#EF4444"
            )
            self.cnpj_valido_flag = False

    # =====================================================
    # TELA AUTOMÁTICO
    # =====================================================
    def _tela_auto(self):
        frame = tk.Frame(self.content, bg="#111827")

        if self.licenca != "FULL":
            tk.Label(
                frame,
                text="Disponível apenas para versão FULL",
                bg="#111827",
                fg="#94A3B8",
                font=("Segoe UI", 12),
            ).pack(expand=True)
            return frame

        self.var_w_origem = tk.StringVar(
            value=self.config_data.get("watcher_origem", "")
        )
        self.var_w_destino = tk.StringVar(
            value=self.config_data.get("watcher_destino", "")
        )
        self.var_autostart = tk.BooleanVar(
            value=self.config_data.get("start_with_windows", False)
        )
        self.var_auto_watcher = tk.BooleanVar(
            value=self.config_data.get("auto_start_watcher", False)
        )

        tk.Label(frame, text="Pasta Monitorada", bg="#111827", fg="white").pack(
            anchor="w"
        )
        tk.Entry(frame, textvariable=self.var_w_origem, bg="#020617", fg="white").pack(
            fill="x"
        )
        tk.Button(frame, text="Selecionar", command=self.sel_w_origem).pack(anchor="e")

        tk.Label(
            frame, text="Destino Organizado", bg="#111827", fg="white", pady=10
        ).pack(anchor="w")
        tk.Entry(frame, textvariable=self.var_w_destino, bg="#020617", fg="white").pack(
            fill="x"
        )
        tk.Button(frame, text="Selecionar", command=self.sel_w_destino).pack(anchor="e")

        self.btn_monitorar = tk.Button(
            frame,
            text="INICIAR MONITORAMENTO",
            command=self.start_watcher,
            bg="#22C55E",
            fg="white",
            relief="flat",
            height=2,
            font=("Segoe UI", 11, "bold"),
        )
        self.btn_monitorar.pack(fill="x", pady=20)

        tk.Checkbutton(
            frame,
            text="Iniciar com Windows",
            variable=self.var_autostart,
            bg="#111827",
            fg="white",
            selectcolor="#020617",
            command=self.toggle_autostart,
        ).pack(anchor="w")

        tk.Checkbutton(
            frame,
            text="Iniciar monitoramento automaticamente",
            variable=self.var_auto_watcher,
            bg="#111827",
            fg="white",
            selectcolor="#020617",
            command=self.toggle_auto_watcher,
        ).pack(anchor="w")

        return frame

    # =====================================================
    # STATUS BAR
    # =====================================================
    def _criar_barra_status(self):
        status = tk.Frame(self, bg="#020617", height=40)
        status.pack(side="bottom", fill="x")

        try:
            dt = datetime.strptime(self.data_expiracao, "%Y-%m-%d")
        except:
            dt = datetime.now()

        dias = max((dt - datetime.now()).days + 1, 0)

        cor = "#22C55E" if self.licenca == "FULL" else "#94A3B8"
        texto = "ASSINATURA FULL" if self.licenca == "FULL" else "VERSÃO TESTE"

        tk.Label(
            status,
            text=f" ● {texto} | {dias} dias restantes ({dt.strftime('%d/%m/%Y')})",
            bg="#020617",
            fg=cor,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=10)

    # =====================================================
    # FUNÇÕES
    # =====================================================
    def sel_origem(self):
        p = filedialog.askdirectory()
        if p:
            self.var_origem.set(p)
            if self.var_cnpj.get():
                self.on_cnpj_change()

    def sel_destino(self):
        p = filedialog.askdirectory()
        if p:
            self.var_destino.set(p)

    def sel_w_origem(self):
        p = filedialog.askdirectory()
        if p:
            self.var_w_origem.set(p)

    def sel_w_destino(self):
        p = filedialog.askdirectory()
        if p:
            self.var_w_destino.set(p)

    def processar_manual(self):
        """
        Executa a organização dos arquivos respeitando as regras de licença e filtros.
        """
        origem = self.var_origem.get()
        destino = self.var_destino.get()
        cnpj_digitado = re.sub(r"\D", "", self.var_cnpj.get())

        # 1. Validações básicas de diretório
        if not origem or not destino or not os.path.exists(origem):
            messagebox.showerror(
                "Erro", "Selecione as pastas de origem e destino corretamente."
            )
            return

        try:
            todos_arquivos = [
                f for f in os.listdir(origem) if f.lower().endswith(".xml")
            ]
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível ler a pasta: {e}")
            return

        if not todos_arquivos:
            messagebox.showwarning("Aviso", "Nenhum XML encontrado na pasta de origem.")
            return

        # 2. Definição da lista de arquivos (Lógica de Filtro vs Tudo)
        arquivos_para_processar = []
        msg_confirmacao = ""

        # REGRA PARA VERSÃO TESTE
        if self.licenca == "TESTE":
            if not getattr(self, "cnpj_valido_flag", False):
                messagebox.showwarning(
                    "Versão TESTE",
                    "No modo TESTE, você deve digitar um CNPJ válido que exista nos arquivos.",
                )
                return

            # Filtra apenas o CNPJ e limita a 10
            for arq in todos_arquivos:
                dados, _ = XMLParser.extrair_dados(os.path.join(origem, arq))
                if (
                    dados
                    and re.sub(r"\D", "", dados.get("emit_cnpj", "")) == cnpj_digitado
                ):
                    arquivos_para_processar.append(arq)
                if len(arquivos_para_processar) >= 10:
                    break

            msg_confirmacao = (
                f"Modo TESTE: {len(arquivos_para_processar)} arquivos do CNPJ {cnpj_digitado} "
                f"serão organizados. Deseja continuar?"
            )

        # REGRA PARA VERSÃO FULL
        else:
            # Se digitou um CNPJ e ele foi validado (existe nos XMLs) -> FILTRA
            if cnpj_digitado and getattr(self, "cnpj_valido_flag", False):
                for arq in todos_arquivos:
                    dados, _ = XMLParser.extrair_dados(os.path.join(origem, arq))
                    if (
                        dados
                        and re.sub(r"\D", "", dados.get("emit_cnpj", ""))
                        == cnpj_digitado
                    ):
                        arquivos_para_processar.append(arq)

                msg_confirmacao = (
                    f"FILTRO ATIVO: Encontramos {len(arquivos_para_processar)} arquivos "
                    f"para o CNPJ {cnpj_digitado}.\n\nDeseja organizar APENAS estes arquivos?"
                )

            # Se campo vazio OU CNPJ digitado errado/inexistente -> PROCESSA TUDO
            else:
                arquivos_para_processar = todos_arquivos
                if not cnpj_digitado:
                    msg_confirmacao = f"Deseja organizar TODOS os {len(todos_arquivos)} arquivos da pasta?"
                else:
                    msg_confirmacao = (
                        f"CNPJ não identificado. Como você possui licença FULL, "
                        f"deseja organizar TODOS os {len(todos_arquivos)} arquivos mesmo assim?"
                    )

        # 3. Confirmação Final
        if not arquivos_para_processar:
            messagebox.showinfo("Aviso", "Nenhum arquivo encontrado para processar.")
            return

        if not messagebox.askyesno("Confirmar Processamento", msg_confirmacao):
            return

        # 4. Execução do Processamento com Barra de Progresso
        estatisticas = defaultdict(int)
        self.progress["maximum"] = len(arquivos_para_processar)

        for i, arq in enumerate(arquivos_para_processar, start=1):
            caminho_completo = os.path.join(origem, arq)
            # Chama sua função global de processamento
            processar_xml(caminho_completo, destino, estatisticas, modo="copy")

            self.progress["value"] = i
            self.update_idletasks()

        # 5. Resumo Final
        resumo = "\n".join(f"● {k}: {v}" for k, v in estatisticas.items() if v > 0)
        messagebox.showinfo(
            "Concluído",
            f"Processamento finalizado com sucesso!\n\n"
            f"Total processado: {len(arquivos_para_processar)}\n\n"
            f"Resumo por tipo:\n{resumo}",
        )

    # =====================================================
    # WATCHER / TRAY
    # =====================================================
    def start_watcher(self):
        if self.watcher and self.watcher.is_alive():
            self.watcher.stop()
            self.watcher = None
            self.btn_monitorar.config(text="INICIAR MONITORAMENTO", bg="#22C55E")
            return

        origem, destino = self.var_w_origem.get(), self.var_w_destino.get()
        if not origem or not destino:
            messagebox.showerror("Erro", "Configure as pastas")
            return

        self.config_data["watcher_origem"] = origem
        self.config_data["watcher_destino"] = destino
        save_config(self.config_data)

        self.watcher = FolderWatcher(
            origem, lambda arq: processar_xml(arq, destino, {}, modo="move")
        )
        self.watcher.start()

        self.btn_monitorar.config(
            text="● MONITORAMENTO ATIVO (Clique para parar)", bg="#16A34A"
        )

    def toggle_autostart(self):
        estado = self.var_autostart.get()

        set_autostart_registry(estado)
        self.config_data["start_with_windows"] = estado
        save_config(self.config_data)

        if self.licenca == "FULL":
            if estado:
                messagebox.showinfo(
                    "Inicialização automática",
                    "O aplicativo agora será iniciado automaticamente com o Windows.",
                )
            else:
                messagebox.showinfo(
                    "Inicialização automática",
                    "O aplicativo não será mais iniciado com o Windows.",
                )

    def toggle_auto_watcher(self):
        estado = self.var_auto_watcher.get()

        self.config_data["auto_start_watcher"] = estado
        save_config(self.config_data)

        if self.licenca == "FULL":
            if estado:
                messagebox.showinfo(
                    "Monitoramento automático",
                    "O monitoramento automático foi ativado.\n"
                    "O sistema iniciará o watcher automaticamente ao abrir o aplicativo.",
                )
            else:
                messagebox.showinfo(
                    "Monitoramento automático",
                    "O monitoramento automático foi desativado.",
                )

    def hide_window(self):
        self.withdraw()

    def show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def _setup_tray_icon(self):
        try:
            image = Image.open("ico.ico")
        except:
            image = Image.new("RGB", (64, 64), color=(73, 109, 137))

        def show(icon, item):
            self.after(0, self.show_window)

        def quit_app(icon, item):
            self.is_quitting = True
            if self.watcher:
                self.watcher.stop()
            self.after(0, self.destroy)
            icon.stop()

        menu = pystray.Menu(
            pystray.MenuItem("Abrir", show, default=True),
            pystray.MenuItem("Sair", quit_app),
        )

        self.icon = pystray.Icon("OrganizadorXML", image, "Organizador XML", menu)
        threading.Thread(target=self.icon.run, daemon=True).start()
