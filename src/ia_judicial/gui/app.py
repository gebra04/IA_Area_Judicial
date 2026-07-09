"""Janela principal (Tkinter): seleção de PDFs, modo, provedor e progresso.

O pipeline roda numa thread separada para a janela não travar; a
comunicação de progresso/erro/resultado com a UI é feita por uma fila,
consumida periodicamente pelo loop principal do Tkinter (`root.after`).

Cada PDF selecionado é um processo distinto e gera um .docx próprio.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ia_judicial.config import Config, carregar_config, salvar_config
from ia_judicial.pipeline.runner import ErroPipeline, executar_lote

_NOMES_ETAPA = {
    "conversao": "Convertendo PDF (OCR)",
    "triagem": "Identificando a fase processual",
    "analise": "Analisando o caso",
    "jurisprudencia": "Pesquisando jurisprudência na internet",
    "redacao": "Redigindo o documento",
    "revisao": "Revisando o resultado",
}


class DialogoConfiguracao(tk.Toplevel):
    def __init__(self, master: tk.Misc, config: Config, ao_salvar):
        super().__init__(master)
        self.title("Configuração")
        self.resizable(False, False)
        self._config = config
        self._ao_salvar = ao_salvar

        ttk.Label(self, text="Chave da API Gemini (recomendado, gratuito):").grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 0)
        )
        self._var_gemini = tk.StringVar(value=config.chave_gemini)
        ttk.Entry(self, textvariable=self._var_gemini, width=50, show="•").grid(
            row=1, column=0, padx=10
        )

        ttk.Label(self, text="Chave da API Claude (opcional):").grid(
            row=2, column=0, sticky="w", padx=10, pady=(10, 0)
        )
        self._var_claude = tk.StringVar(value=config.chave_claude)
        ttk.Entry(self, textvariable=self._var_claude, width=50, show="•").grid(
            row=3, column=0, padx=10
        )

        ttk.Label(self, text="Pasta de saída dos documentos:").grid(
            row=4, column=0, sticky="w", padx=10, pady=(10, 0)
        )
        quadro_pasta = ttk.Frame(self)
        quadro_pasta.grid(row=5, column=0, padx=10, sticky="we")
        self._var_pasta = tk.StringVar(value=config.pasta_saida)
        ttk.Entry(quadro_pasta, textvariable=self._var_pasta, width=40).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(quadro_pasta, text="Escolher...", command=self._escolher_pasta).pack(
            side="left", padx=(5, 0)
        )

        quadro_botoes = ttk.Frame(self)
        quadro_botoes.grid(row=6, column=0, pady=10)
        ttk.Button(quadro_botoes, text="Salvar", command=self._salvar).pack(
            side="left", padx=5
        )
        ttk.Button(quadro_botoes, text="Cancelar", command=self.destroy).pack(
            side="left", padx=5
        )

        self.transient(master)
        self.grab_set()

    def _escolher_pasta(self) -> None:
        pasta = filedialog.askdirectory(initialdir=self._var_pasta.get() or None)
        if pasta:
            self._var_pasta.set(pasta)

    def _salvar(self) -> None:
        self._config.chave_gemini = self._var_gemini.get().strip()
        self._config.chave_claude = self._var_claude.get().strip()
        self._config.pasta_saida = self._var_pasta.get().strip()
        if not self._config.configurada():
            messagebox.showerror(
                "Configuração incompleta",
                "Configure ao menos uma chave de API (Gemini ou Claude) para continuar.",
                parent=self,
            )
            return
        salvar_config(self._config)
        self._ao_salvar(self._config)
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("IA Área Judicial")
        self.geometry("580x480")
        self.resizable(False, False)

        self._config = carregar_config()
        self._pdfs: list[Path] = []
        self._fila_eventos: queue.Queue = queue.Queue()

        self._montar_widgets()
        self.after(100, self._processar_fila)

        if not self._config.configurada():
            self.after(200, self._abrir_configuracao)

    def _montar_widgets(self) -> None:
        quadro = ttk.Frame(self, padding=15)
        quadro.pack(fill="both", expand=True)

        ttk.Label(
            quadro,
            text="1. Selecione os PDFs — cada PDF é um processo e gera um documento próprio",
        ).pack(anchor="w")
        quadro_pdfs = ttk.Frame(quadro)
        quadro_pdfs.pack(fill="x", pady=(2, 10))
        self._lista_pdfs = tk.Listbox(quadro_pdfs, height=6)
        self._lista_pdfs.pack(side="left", fill="both", expand=True)
        quadro_botoes_pdf = ttk.Frame(quadro_pdfs)
        quadro_botoes_pdf.pack(side="left", padx=(5, 0), fill="y")
        ttk.Button(quadro_botoes_pdf, text="Adicionar...", command=self._adicionar_pdfs).pack(
            fill="x"
        )
        ttk.Button(quadro_botoes_pdf, text="Remover", command=self._remover_pdf_selecionado).pack(
            fill="x", pady=(5, 0)
        )

        ttk.Label(quadro, text="2. Escolha o modo de resposta").pack(anchor="w")
        self._var_modo = tk.StringVar(value="analise")
        quadro_modo = ttk.Frame(quadro)
        quadro_modo.pack(fill="x", pady=(2, 10))
        ttk.Radiobutton(
            quadro_modo, text="Análise do caso", variable=self._var_modo, value="analise"
        ).pack(side="left")
        ttk.Radiobutton(
            quadro_modo, text="Minuta de decisão", variable=self._var_modo, value="minuta"
        ).pack(side="left", padx=(15, 0))

        ttk.Label(quadro, text="3. Provedor de IA").pack(anchor="w")
        self._var_provedor = tk.StringVar(value=self._config.provedor_padrao)
        quadro_provedor = ttk.Frame(quadro)
        quadro_provedor.pack(fill="x", pady=(2, 5))
        ttk.Radiobutton(
            quadro_provedor, text="Gemini (gratuito)", variable=self._var_provedor, value="gemini"
        ).pack(side="left")
        ttk.Radiobutton(
            quadro_provedor, text="Claude", variable=self._var_provedor, value="claude"
        ).pack(side="left", padx=(15, 0))
        ttk.Button(quadro_provedor, text="Configurar chaves...", command=self._abrir_configuracao).pack(
            side="right"
        )

        self._var_jurisprudencia = tk.BooleanVar(value=self._config.buscar_jurisprudencia)
        ttk.Checkbutton(
            quadro,
            text="Pesquisar jurisprudência na internet (opcional — sujeito a limites/custo)",
            variable=self._var_jurisprudencia,
            command=self._salvar_preferencia_jurisprudencia,
        ).pack(anchor="w", pady=(0, 10))

        self._barra_progresso = ttk.Progressbar(quadro, mode="determinate", maximum=1.0)
        self._barra_progresso.pack(fill="x", pady=(10, 5))
        self._label_status = ttk.Label(quadro, text="Pronto.")
        self._label_status.pack(anchor="w")

        self._botao_gerar = ttk.Button(quadro, text="Gerar documentos", command=self._iniciar_pipeline)
        self._botao_gerar.pack(pady=(15, 0))

    def _adicionar_pdfs(self) -> None:
        caminhos = filedialog.askopenfilenames(
            title="Selecione os PDFs (um por processo)", filetypes=[("PDF", "*.pdf")]
        )
        for caminho in caminhos:
            if Path(caminho) not in self._pdfs:
                self._pdfs.append(Path(caminho))
                self._lista_pdfs.insert("end", Path(caminho).name)

    def _remover_pdf_selecionado(self) -> None:
        selecao = self._lista_pdfs.curselection()
        for indice in reversed(selecao):
            self._lista_pdfs.delete(indice)
            del self._pdfs[indice]

    def _abrir_configuracao(self) -> None:
        DialogoConfiguracao(self, self._config, self._on_config_salva)

    def _on_config_salva(self, config: Config) -> None:
        self._config = config
        self._var_provedor.set(config.provedor_padrao)

    def _salvar_preferencia_jurisprudencia(self) -> None:
        self._config.buscar_jurisprudencia = self._var_jurisprudencia.get()
        salvar_config(self._config)

    def _iniciar_pipeline(self) -> None:
        if not self._pdfs:
            messagebox.showwarning("Nenhum PDF selecionado", "Adicione ao menos um PDF.")
            return
        if not self._config.configurada():
            messagebox.showwarning("Configuração pendente", "Configure uma chave de API primeiro.")
            self._abrir_configuracao()
            return

        self._botao_gerar.config(state="disabled")
        self._barra_progresso["value"] = 0
        self._label_status.config(text="Iniciando...")

        pdfs = list(self._pdfs)
        modo = self._var_modo.get()
        provedor = self._var_provedor.get()
        buscar = self._var_jurisprudencia.get()

        thread = threading.Thread(
            target=self._rodar_pipeline_em_thread,
            args=(pdfs, modo, provedor, buscar),
            daemon=True,
        )
        thread.start()

    def _rodar_pipeline_em_thread(
        self, pdfs: list[Path], modo: str, provedor: str, buscar: bool
    ) -> None:
        def on_progress(etapa: str, fracao: float, rotulo: str) -> None:
            self._fila_eventos.put(("progresso", etapa, fracao, rotulo))

        try:
            casos = executar_lote(
                pdfs,
                modo=modo,
                provedor=provedor,
                buscar_jurisprudencia=buscar,
                config=self._config,
                on_progress=on_progress,
            )
            self._fila_eventos.put(("concluido", casos))
        except ErroPipeline as e:
            self._fila_eventos.put(("erro", str(e)))
        except Exception as e:  # segurança: nunca deixar um traceback cru chegar à GUI
            self._fila_eventos.put(("erro", f"Erro inesperado: {e}"))

    def _processar_fila(self) -> None:
        try:
            while True:
                evento = self._fila_eventos.get_nowait()
                self._tratar_evento(evento)
        except queue.Empty:
            pass
        self.after(100, self._processar_fila)

    def _tratar_evento(self, evento: tuple) -> None:
        tipo = evento[0]
        if tipo == "progresso":
            _, etapa, fracao, rotulo = evento
            self._barra_progresso["value"] = fracao
            self._label_status.config(
                text=f"{rotulo} — {_NOMES_ETAPA.get(etapa, etapa)}"
            )
        elif tipo == "concluido":
            _, casos = evento
            self._barra_progresso["value"] = 1.0
            self._botao_gerar.config(state="normal")
            self._mostrar_resultado_lote(casos)
        elif tipo == "erro":
            _, mensagem = evento
            self._label_status.config(text="Erro.")
            self._botao_gerar.config(state="normal")
            messagebox.showerror("Erro ao gerar documentos", mensagem)

    def _mostrar_resultado_lote(self, casos: list) -> None:
        sucessos = [c for c in casos if c.erro is None]
        falhas = [c for c in casos if c.erro is not None]

        self._label_status.config(
            text=f"Concluído: {len(sucessos)} documento(s) gerado(s)"
            + (f", {len(falhas)} falha(s)" if falhas else "")
        )

        linhas = []
        if sucessos:
            linhas.append("Documentos gerados:")
            linhas.extend(f"  • {c.caminho_docx.name}" for c in sucessos)
        if falhas:
            linhas.append("\nFalharam:")
            linhas.extend(f"  • {c.caminho_pdf.name}: {c.erro}" for c in falhas)

        if not sucessos:
            messagebox.showerror("Nenhum documento gerado", "\n".join(linhas))
            return

        if len(sucessos) == 1:
            if messagebox.askyesno(
                "Documento gerado",
                "\n".join(linhas) + f"\n\nSalvo em:\n{sucessos[0].caminho_docx}\n\nAbrir agora?",
            ):
                webbrowser.open(sucessos[0].caminho_docx.as_uri())
        else:
            pasta = sucessos[0].caminho_docx.parent
            if messagebox.askyesno(
                "Documentos gerados",
                "\n".join(linhas) + f"\n\nPasta de saída:\n{pasta}\n\nAbrir a pasta agora?",
            ):
                webbrowser.open(pasta.as_uri())


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
