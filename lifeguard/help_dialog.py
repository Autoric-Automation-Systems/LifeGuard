"""Ajuda e informações sobre o aplicativo."""

import tkinter as tk
import webbrowser
from tkinter import messagebox, scrolledtext, ttk

from .resources import ASSETS_DIR


class HelpDialogs:
    def __init__(self, parent):
        self.parent = parent

    def show_contents(self):
        window = tk.Toplevel(self.parent)
        window.title("Ajuda do LifeGuard")
        window.transient(self.parent)
        window.grab_set()
        window.geometry("560x420")
        window.minsize(440, 320)

        content = scrolledtext.ScrolledText(
            window,
            wrap="word",
            padx=12,
            pady=10,
            font=("Segoe UI", 10),
        )
        content.pack(fill="both", expand=True, padx=12, pady=(12, 8))
        content.insert(
            "1.0",
            "Primeiros passos\n"
            "1. Abra Configurações e escolha uma imagem estática da piscina.\n"
            "2. Use Delimitar área para marcar o contorno da piscina na imagem.\n"
            "3. Na aba Escolher da tela principal, inicie o modo automático "
            "para ver a simulação.\n\n"
            "Cadastros e histórico\n"
            "Use a aba Escolher para selecionar alguém e controlar o modo "
            "manual ou automático. A aba Cadastros permite pesquisar, adicionar "
            "e editar responsáveis e dependentes. A aba Eventos mostra os "
            "registros recentes e abre o histórico completo. No modo automático, "
            "pessoas cadastradas são simuladas com a foto local associada ao "
            "cadastro; sem foto, a cena mostra SEM FOTO. Sem cadastros, o app "
            "mantém as pessoas demonstrativas Pessoa1 e Pessoa2.\n\n"
            "A foto pode ser substituída ou removida deixando o campo vazio; "
            "o vínculo de responsável é preservado e continua validado.\n\n"
            "Fotos e simulação\n"
            "Fotos PNG, JPG/JPEG e BMP são carregadas localmente como miniaturas. "
            "Ao escolher uma foto, arraste para selecionar o corte ou use a foto inteira; "
            "o arquivo original permanece intacto.\n"
            "A cena e os estados são simulados; não há câmera nem reconhecimento facial.\n\n"
            "Imagens do projeto\n"
            "O logo do LifeGuard e o favicon do aplicativo são carregados "
            "da pasta assets/images/. O logo da Autoric e o site do "
            "desenvolvedor ficam na opção Sobre.\n\n"
            "Importante\n"
            "Esta versão é um protótipo: pessoas, submersão e alertas são "
            "simulados. Não substitui supervisão humana nem equipamentos "
            "de segurança, não detecta pessoas por câmera e não reconhece rostos.",
        )
        content.configure(state="disabled")
        ttk.Button(window, text="Fechar", command=window.destroy).pack(
            anchor="e", padx=12, pady=(0, 12)
        )

    def show_about(self):
        window = tk.Toplevel(self.parent)
        window.title("Sobre o LifeGuard")
        window.transient(self.parent)
        window.grab_set()
        window.resizable(False, False)

        developer_logo = tk.PhotoImage(
            master=window,
            file=str(ASSETS_DIR / "logo-dev.png"),
        )
        max_width = 420
        max_height = 150
        scale = max(
            1,
            (developer_logo.width() + max_width - 1) // max_width,
            (developer_logo.height() + max_height - 1) // max_height,
        )
        window._developer_logo = developer_logo.subsample(scale, scale)

        ttk.Label(window, image=window._developer_logo).pack(
            padx=24,
            pady=(20, 12),
        )
        ttk.Label(
            window,
            text="LifeGuard",
            font=("Segoe UI", 16, "bold"),
        ).pack()
        ttk.Label(
            window,
            text="Protótipo local para simulação de monitoramento de piscina.\n"
            "Desenvolvido por Autoric Automação e Sistemas.\n"
            "Câmera e detecção automática ainda não implementadas.",
            justify="center",
        ).pack(padx=24, pady=(6, 12))

        actions = ttk.Frame(window)
        actions.pack(fill="x", padx=20, pady=(0, 16))
        ttk.Button(
            actions,
            text="www.autoric.com.br",
            command=lambda: self._open_developer_site(window),
        ).pack(side="left")
        ttk.Button(
            actions,
            text="Fechar",
            command=window.destroy,
        ).pack(side="right")

    @staticmethod
    def _open_developer_site(parent):
        try:
            opened = webbrowser.open_new_tab("https://www.autoric.com.br")
        except OSError as error:
            messagebox.showerror(
                "Site indisponível",
                f"Não foi possível abrir o site da Autoric:\n{error}",
                parent=parent,
            )
            return
        if not opened:
            messagebox.showerror(
                "Navegador indisponível",
                "Não foi possível abrir o navegador para acessar www.autoric.com.br.",
                parent=parent,
            )
