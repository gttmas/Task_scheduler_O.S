from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QPushButton, QScrollArea, QFileDialog, QMessageBox
)
from PySide6.QtCore import Qt

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch


class GanttPage(QWidget):
    """Página de Visualização do Diagrama de Gantt da Simulação."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        """Função que inicia a interface da página de visualização do diagrama de gantt"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        gantt_box = QGroupBox("Visualização Gráfica da Execução ao Longo do Tempo")
        gantt_layout = QVBoxLayout(gantt_box)

        # ------------------------------------------------------------------------ criação do diagrama de gantt
        self.figure = Figure(figsize=(8, 4), dpi=100)
        self.figure.patch.set_facecolor('#1E1E1E')
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasQTAgg(self.figure)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.canvas)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; }")

        gantt_layout.addWidget(self.scroll_area)
        layout.addWidget(gantt_box, 1)

        # adiciona a área inferior
        bottom_box = QWidget()
        bottom_layout = QHBoxLayout(bottom_box)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        legend_box = QGroupBox("Legenda de Elementos Gráficos e Eventos")
        legend_layout = QVBoxLayout(legend_box)

        # primeira linha da legenda: padrões de preenchimento e estados
        row1_layout = QHBoxLayout()
        row1_layout.setAlignment(Qt.AlignCenter)
        row1_layout.setSpacing(18)

        lbl_leg1 = QLabel("<span style='color:#2ECC71;'>■</span> Periódica (Sólido)")
        lbl_leg2 = QLabel("<span style='color:#3498DB;'>╬</span> Servidor (Hachura Cruzada + Borda Tracejada)")
        lbl_leg3 = QLabel("<span style='color:#E67E22;'>⠿</span> Aperiódica/Esporádica (Pontilhado + Borda do Servidor)")
        lbl_leg4 = QLabel("⬜ Pronta")
        lbl_leg5 = QLabel("▧ Suspensa")
        lbl_leg6 = QLabel("[Vazio] Inativa / Ociosa")

        for lbl in [lbl_leg1, lbl_leg2, lbl_leg3, lbl_leg4, lbl_leg5, lbl_leg6]:
            lbl.setStyleSheet("font-size: 11px; font-weight: bold;")
            row1_layout.addWidget(lbl)

        # segunda linha da legenda: marcadores de eventos
        row2_layout = QHBoxLayout()
        row2_layout.setAlignment(Qt.AlignCenter)
        row2_layout.setSpacing(30)

        lbl_ev1 = QLabel("<span style='color:#00FF00;'>▲</span> Chegada (Release)")
        lbl_ev2 = QLabel("<span style='color:#00BFFF;'>■</span> Término")
        lbl_ev3 = QLabel("<span style='color:#F39C12;'>■</span> Início Suspensão")
        lbl_ev4 = QLabel("<span style='color:#F39C12;'>▶</span> Fim Suspensão")
        lbl_ev5 = QLabel("<span style='color:#E74C3C;'>▼</span> Perda de Prazo")

        for lbl in [lbl_ev1, lbl_ev2, lbl_ev3, lbl_ev4, lbl_ev5]:
            lbl.setStyleSheet("font-size: 11px; font-weight: bold; background: transparent;")
            row2_layout.addWidget(lbl)

        legend_layout.addLayout(row1_layout)
        legend_layout.addLayout(row2_layout)
        bottom_layout.addWidget(legend_box, 1)

        # botão de salvamento do diagrama de gantt em uma imagem
        self.btn_export = QPushButton("💾 Exportar Imagem do Gantt (SVG)")
        self.btn_export.setStyleSheet("background-color: gray; color: white; font-weight: bold; padding: 10px; min-width: 200px;")
        self.btn_export.clicked.connect(self.exportar_imagem)
        bottom_layout.addWidget(self.btn_export)

        layout.addWidget(bottom_box)

    @staticmethod
    def _format_y_label(tid: str, tipo_entidade: str, tipo_servidor: str | None) -> str:
        """Formata o rótulo do eixo Y para diferenciar periódicas, aperiódicas, esporádicas e servidores."""
        if tipo_entidade == "SERVIDOR" and tipo_servidor:
            return f"{tid} [{tipo_servidor}]"
        if tipo_entidade == "APERIODICA":
            return f"{tid} [AP]"
        if tipo_entidade == "ESPORADICA":
            return f"{tid} [ESP]"
        return tid

    @staticmethod
    def _desenhar_barra_execucao(
        ax,
        y_pos: float,
        t: int,
        cor_tarefa: str,
        tipo_entidade: str,
        is_server: bool,
        cor_servidor_atendente: str | None = None,
        dark_mode: bool = True,
        base_zorder: float = 3,
    ):
        """Desenha o bloco de execução com padrão visual específico por tipo de entidade."""
        if is_server or tipo_entidade == "SERVIDOR":
            # Servidor: fundo translúcido + hachura cruzada + borda espessa tracejada na cor do servidor
            ax.barh(
                y_pos, 1, left=t,
                facecolor=cor_tarefa, alpha=0.25, edgecolor="none",
                zorder=base_zorder
            )
            ax.barh(
                y_pos, 1, left=t,
                facecolor="none", edgecolor=cor_tarefa,
                hatch="xxx", linewidth=2.0, linestyle="--",
                zorder=base_zorder + 0.1
            )
        elif tipo_entidade in ("APERIODICA", "ESPORADICA"):
            # Aperiódica / Esporádica: fundo translúcido + pontilhado na cor da tarefa + borda espessa contínua (cor do servidor)
            cor_borda = cor_servidor_atendente if cor_servidor_atendente else cor_tarefa
            ax.barh(
                y_pos, 1, left=t,
                facecolor=cor_tarefa, alpha=0.25, edgecolor="none",
                zorder=base_zorder
            )
            ax.barh(
                y_pos, 1, left=t,
                facecolor="none", edgecolor=cor_tarefa,
                hatch="...", linewidth=0,
                zorder=base_zorder + 0.1
            )
            ax.barh(
                y_pos, 1, left=t,
                facecolor="none", edgecolor=cor_borda,
                linewidth=2.2, linestyle="-",
                zorder=base_zorder + 0.2
            )
        else:
            # Periódica: comportamento original (preenchimento sólido + borda preta fina)
            ax.barh(
                y_pos, 1, left=t,
                color=cor_tarefa, edgecolor="black",
                linewidth=1.0 if dark_mode else 1.2,
                zorder=base_zorder
            )

    def render_state(self, state: dict):
        """Desenha o gráfico consumindo o histórico salvo pelo Motor."""
        if not state:
            return

        self.simulacao_finalizada = state.get("is_finished", False)
        if self.simulacao_finalizada:
            self.btn_export.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px; min-width: 200px;")
        else:
            self.btn_export.setStyleSheet("background-color: gray; color: white; font-weight: bold; padding: 10px; min-width: 200px;")

        self.ax.clear()

        self.ax.set_facecolor('#1E1E1E')
        self.ax.tick_params(colors='white')
        for spine in self.ax.spines.values():
            spine.set_color('#555555')

        self.ax.grid(True, axis='x', linestyle=':', color='#555555')

        historico = state.get("history", [])
        tick_atual = state.get("tick", 0)

        tcbs_atuais = state.get("tcbs", [])
        task_ids = [tcb.id for tcb in tcbs_atuais]
        task_labels = [
            self._format_y_label(
                tcb.id,
                getattr(tcb, "tipo_entidade", "PERIODICA"),
                getattr(tcb, "tipo_servidor", None)
            )
            for tcb in tcbs_atuais
        ]
        num_tasks = len(task_ids)

        # --------------------------- guardando dados da simulação para a função de exportação da imagem ---------------------------
        self._export_data = {
            "tick": tick_atual,
            "task_ids": task_ids,
            "task_labels": task_labels,
            "history_primitives": []
        }
        for snap in historico:
            self._export_data["history_primitives"].append({
                "tick": snap["tick"],
                "cpus": [{"status": c.status, "current_task_id": c.current_task_id, "cpu_id": c.cpu_id} for c in snap["cpus"]],
                "tcbs": [
                    {
                        "id": t.id,
                        "ingresso": t.ingresso,
                        "estado": t.estado,
                        "color": t.color,
                        "execucoes_concluidas": t.execucoes_concluidas,
                        "prazo_absoluto": t.prazo_absoluto,
                        "prazo_relativo": getattr(t, "prazo_relativo", 0),
                        "tipo_entidade": getattr(t, "tipo_entidade", "PERIODICA"),
                        "is_server": getattr(t, "is_server", False),
                        "tipo_servidor": getattr(t, "tipo_servidor", None),
                        "tarefa_atendida_id": getattr(t, "tarefa_atendida_id", None),
                        "cpu_alocada": getattr(t, "cpu_alocada", None),
                        "eventos_absolutos": list(getattr(t, "eventos_absolutos", [])),
                        "prazos_pendentes": [
                            inst["prazo_absoluto"]
                            for inst in getattr(t, "instancias_pendentes", [])
                            if isinstance(inst, dict) and "prazo_absoluto" in inst
                        ],
                    }
                    for t in snap["tcbs"]
                ]
            })
        # ---------------------------------------------------------------------------------------------------------------------------

        task_y_map = {tid: i + 1 for i, tid in enumerate(task_ids)}

        self.ax.set_yticks(range(1, num_tasks + 1))
        self.ax.set_yticklabels(task_labels)
        self.ax.set_ylim(0.5, num_tasks + 0.5)

        prev_tcbs = {}

        for snap in historico:
            t = snap["tick"]
            tcbs_snap = snap["tcbs"]
            cpus_snap = snap["cpus"]

            task_to_cpu = {}
            for cpu in cpus_snap:
                if cpu.status == "EXECUTANDO" and cpu.current_task_id:
                    task_to_cpu[cpu.current_task_id] = cpu.cpu_id

            # Mapeia a cor do servidor ativo para a tarefa aperiódica/esporádica atendida neste tick
            task_to_server_color = {}
            for tcb_srv in tcbs_snap:
                if (
                    getattr(tcb_srv, "is_server", False)
                    and tcb_srv.estado == "EXECUTANDO"
                    and getattr(tcb_srv, "tarefa_atendida_id", None)
                ):
                    task_to_server_color[tcb_srv.tarefa_atendida_id] = f"#{tcb_srv.color.lstrip('#')}"

            for tcb in tcbs_snap:
                tid = tcb.id
                if tid not in task_y_map:
                    continue

                y_pos = task_y_map[tid]
                cor_tarefa = f"#{tcb.color.lstrip('#')}"
                tipo_entidade = getattr(tcb, "tipo_entidade", "PERIODICA")
                is_server = getattr(tcb, "is_server", False)
                tarefa_atendida_id = getattr(tcb, "tarefa_atendida_id", None)
                eventos_absolutos = getattr(tcb, "eventos_absolutos", [])

                if t >= tcb.ingresso:
                    if tcb.estado == "EXECUTANDO":
                        self._desenhar_barra_execucao(
                            ax=self.ax,
                            y_pos=y_pos,
                            t=t,
                            cor_tarefa=cor_tarefa,
                            tipo_entidade=tipo_entidade,
                            is_server=is_server,
                            cor_servidor_atendente=task_to_server_color.get(tid),
                            dark_mode=True,
                            base_zorder=2,
                        )

                        cpu_id = task_to_cpu.get(tid)
                        if cpu_id is None:
                            cpu_id = getattr(tcb, "cpu_alocada", None)

                        if cpu_id is not None:
                            if is_server and tarefa_atendida_id:
                                texto_barra = f"P{cpu_id}→{tarefa_atendida_id}"
                                fonte_barra = 6
                            else:
                                texto_barra = f"P{cpu_id}"
                                fonte_barra = 7

                            usa_fundo_texto = is_server or tipo_entidade in ("SERVIDOR", "APERIODICA", "ESPORADICA")
                            bbox_texto = dict(facecolor="#1E1E1E", alpha=0.75, edgecolor="none", pad=0.6) if usa_fundo_texto else None

                            self.ax.text(
                                t + 0.5, y_pos, texto_barra,
                                ha='center', va='center',
                                color='white', fontsize=fonte_barra, fontweight='bold',
                                bbox=bbox_texto, zorder=3.5
                            )

                    elif tcb.estado == "PRONTA":
                        self.ax.barh(y_pos, 1, left=t, color="#FFFFFF", edgecolor="black", zorder=2)

                    elif tcb.estado == "SUSPENSA":
                        self.ax.barh(y_pos, 1, left=t, color="#555555", edgecolor="black", hatch="///", zorder=2)

                prev_tcb = prev_tcbs.get(tid)

                # EVENTO: chegada (release)
                if not is_server and tcb.estado != "CANCELADA":
                    is_release = False
                    if tipo_entidade == "ESPORADICA":
                        is_release = (t in eventos_absolutos)
                    elif tipo_entidade == "APERIODICA":
                        is_release = (t == tcb.ingresso)
                    else:
                        is_release = (
                            t == tcb.ingresso
                            or (prev_tcb and prev_tcb.estado in ["CONCLUIDA", "AGUARDANDO"] and tcb.estado in ["PRONTA", "EXECUTANDO"])
                            or (prev_tcb and prev_tcb.execucoes_concluidas < tcb.execucoes_concluidas and tcb.estado in ["PRONTA", "EXECUTANDO"])
                        )

                    if is_release:
                        self.ax.text(t, y_pos + 0.38, "▲", color="#00FF00", ha="center", va="center", fontsize=9, zorder=5)
                        self.ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#00FF00", linewidth=1.5, zorder=4)

                if prev_tcb:
                    # EVENTO: término
                    if not is_server and prev_tcb.execucoes_concluidas < tcb.execucoes_concluidas:
                        self.ax.text(t, y_pos - 0.38, "■", color="#00BFFF", ha="center", va="center", fontsize=8, zorder=5)
                        self.ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#00BFFF", linewidth=1.5, zorder=4)

                    # EVENTO: início suspensão
                    if prev_tcb.estado != "SUSPENSA" and tcb.estado == "SUSPENSA":
                        self.ax.text(t, y_pos, "■", color="#F39C12", ha="center", va="center", fontsize=9, zorder=5)

                    # EVENTO: fim suspensão
                    if prev_tcb.estado == "SUSPENSA" and tcb.estado not in ["SUSPENSA", "CANCELADA"]:
                        self.ax.text(t, y_pos, "▶", color="#F39C12", ha="center", va="center", fontsize=9, zorder=5)

                # EVENTO: perda de prazo
                prazos_pendentes = [
                    inst["prazo_absoluto"]
                    for inst in getattr(tcb, "instancias_pendentes", [])
                    if isinstance(inst, dict) and "prazo_absoluto" in inst
                ]
                estourou_prazo = (
                    (tcb.prazo_absoluto is not None and t == tcb.prazo_absoluto)
                    or (tipo_entidade == "ESPORADICA" and t in prazos_pendentes)
                )
                if (
                    not is_server
                    and getattr(tcb, "prazo_relativo", 0) > 0
                    and estourou_prazo
                    and tcb.estado not in ["CONCLUIDA", "CANCELADA", "NÃO INICIADA", "AGUARDANDO"]
                ):
                    self.ax.text(t, y_pos + 0.38, "▼", color="#E74C3C", ha="center", va="center", fontsize=9, zorder=6)
                    self.ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#E74C3C", linewidth=1.5, zorder=4)

                prev_tcbs[tid] = tcb

        limite_x = max(15, tick_atual + 2)
        self.ax.set_xlim(0, limite_x)
        self.ax.set_xticks(range(0, limite_x + 1))
        self.ax.set_xlabel("Tempo (Ticks)", color='white')

        largura_minima = max(800, limite_x * 25)
        self.canvas.setMinimumWidth(largura_minima)
        altura_minima = max(300, num_tasks * 35)
        self.canvas.setMinimumHeight(altura_minima)

        self.figure.tight_layout()
        self.canvas.draw()

    def exportar_imagem(self):
        """Exporta uma figura do diagrama de Gantt com os valores da simulação completa em formato SVG"""
        if not hasattr(self, '_export_data') or not self._export_data:
            QMessageBox.warning(self, "Aviso", "Não há dados de simulação para exportar.")
            return

        if not getattr(self, 'simulacao_finalizada', False):
            QMessageBox.warning(
                self,
                "Erro",
                "Conclua a simulação antes de exportar."
            )
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Salvar Diagrama de Gantt", "diagrama_gantt.svg", "Imagens Vetoriais (*.svg)"
        )

        if not file_path:
            return

        try:
            data = self._export_data
            historico = data["history_primitives"]
            tick_atual = data["tick"]
            task_ids = data["task_ids"]
            task_labels = data.get("task_labels", task_ids)

            num_tasks = len(task_ids)
            if num_tasks == 0:
                return

            task_y_map = {tid: i + 1 for i, tid in enumerate(task_ids)}
            limite_x = max(15, tick_atual + 2)

            largura_fig = max(10, limite_x * 0.25)
            altura_fig = max(5, num_tasks * 0.4 + 0.8)
            tamanho_fonte_y = max(6, 12 - (num_tasks // 5))
            tamanho_fonte_x = max(6, 12 - (limite_x // 15))
            tamanho_fonte_cpu = max(5, 10 - (limite_x // 20))

            export_fig = Figure(figsize=(largura_fig, altura_fig))
            export_fig.patch.set_facecolor('white')
            ax = export_fig.add_subplot(111)
            ax.set_facecolor('white')

            prev_tcbs = {}

            for snap in historico:
                t = snap["tick"]

                task_to_cpu = {}
                for cpu in snap["cpus"]:
                    if cpu["status"] == "EXECUTANDO" and cpu["current_task_id"]:
                        task_to_cpu[cpu["current_task_id"]] = cpu["cpu_id"]

                task_to_server_color = {}
                for tcb_srv in snap["tcbs"]:
                    if (
                        tcb_srv.get("is_server", False)
                        and tcb_srv["estado"] == "EXECUTANDO"
                        and tcb_srv.get("tarefa_atendida_id")
                    ):
                        task_to_server_color[tcb_srv["tarefa_atendida_id"]] = f"#{tcb_srv['color'].lstrip('#')}"

                for tcb in snap["tcbs"]:
                    tid = tcb["id"]
                    if tid not in task_y_map:
                        continue

                    y_pos = task_y_map[tid]
                    tipo_entidade = tcb.get("tipo_entidade", "PERIODICA")
                    is_server = tcb.get("is_server", False)
                    tarefa_atendida_id = tcb.get("tarefa_atendida_id")
                    eventos_absolutos = tcb.get("eventos_absolutos", [])

                    if t >= tcb["ingresso"]:
                        if tcb["estado"] == "EXECUTANDO":
                            cor_tarefa = f"#{tcb['color'].lstrip('#')}"
                            self._desenhar_barra_execucao(
                                ax=ax,
                                y_pos=y_pos,
                                t=t,
                                cor_tarefa=cor_tarefa,
                                tipo_entidade=tipo_entidade,
                                is_server=is_server,
                                cor_servidor_atendente=task_to_server_color.get(tid),
                                dark_mode=False,
                                base_zorder=3,
                            )

                            cpu_id = task_to_cpu.get(tid)
                            if cpu_id is None:
                                cpu_id = tcb.get("cpu_alocada")

                            if cpu_id is not None:
                                if is_server and tarefa_atendida_id:
                                    texto_barra = f"{cpu_id}→{tarefa_atendida_id}"
                                    fonte_barra = max(4, tamanho_fonte_cpu - 2)
                                else:
                                    texto_barra = f"{cpu_id}"
                                    fonte_barra = tamanho_fonte_cpu

                                usa_fundo_texto = is_server or tipo_entidade in ("SERVIDOR", "APERIODICA", "ESPORADICA")
                                bbox_texto = dict(facecolor="white", alpha=0.82, edgecolor="none", pad=0.5) if usa_fundo_texto else None
                                cor_texto = "black" if usa_fundo_texto else "white"

                                ax.text(
                                    t + 0.5, y_pos, texto_barra,
                                    ha='center', va='center',
                                    color=cor_texto, fontweight='bold',
                                    fontsize=fonte_barra, bbox=bbox_texto, zorder=4
                                )

                        elif tcb["estado"] == "PRONTA":
                            ax.barh(y_pos, 1, left=t, color="white", edgecolor="black", linewidth=1.2, zorder=3)

                        elif tcb["estado"] == "SUSPENSA":
                            ax.barh(y_pos, 1, left=t, color="#555555", edgecolor="black", hatch="///", zorder=3)

                    prev_tcb = prev_tcbs.get(tid)

                    # EVENTO: Chegada (▲ verde)
                    if not is_server and tcb["estado"] != "CANCELADA":
                        is_release = False
                        if tipo_entidade == "ESPORADICA":
                            is_release = (t in eventos_absolutos)
                        elif tipo_entidade == "APERIODICA":
                            is_release = (t == tcb["ingresso"])
                        else:
                            is_release = (
                                t == tcb["ingresso"]
                                or (prev_tcb and prev_tcb["estado"] in ["CONCLUIDA", "AGUARDANDO"] and tcb["estado"] in ["PRONTA", "EXECUTANDO"])
                                or (prev_tcb and prev_tcb.get("execucoes_concluidas", 0) < tcb.get("execucoes_concluidas", 0) and tcb["estado"] in ["PRONTA", "EXECUTANDO"])
                            )

                        if is_release:
                            ax.text(t, y_pos + 0.38, "▲", color="#00FF00", ha="center", va="center", fontsize=9, zorder=5)
                            ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#00FF00", linewidth=1.5, zorder=4)

                    if prev_tcb:
                        # EVENTO: Término (■ azul)
                        if not is_server and prev_tcb.get("execucoes_concluidas", 0) < tcb.get("execucoes_concluidas", 0):
                            ax.text(t, y_pos - 0.38, "■", color="#00BFFF", ha="center", va="center", fontsize=8, zorder=5)
                            ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#00BFFF", linewidth=1.5, zorder=4)

                        # EVENTO: Início Suspensão (■ laranja)
                        if prev_tcb["estado"] != "SUSPENSA" and tcb["estado"] == "SUSPENSA":
                            ax.text(t, y_pos, "■", color="#F39C12", ha="center", va="center", fontsize=9, zorder=5)

                        # EVENTO: Fim Suspensão (▶ laranja)
                        if prev_tcb["estado"] == "SUSPENSA" and tcb["estado"] not in ["SUSPENSA", "CANCELADA"]:
                            ax.text(t, y_pos, "▶", color="#F39C12", ha="center", va="center", fontsize=9, zorder=5)

                    # EVENTO: Perda de Prazo (▼ vermelho)
                    prazo_abs = tcb.get("prazo_absoluto")
                    prazos_pendentes = tcb.get("prazos_pendentes", [])
                    estourou_prazo = (
                        (prazo_abs is not None and t == prazo_abs)
                        or (tipo_entidade == "ESPORADICA" and t in prazos_pendentes)
                    )
                    if (
                        not is_server
                        and tcb.get("prazo_relativo", 0) > 0
                        and estourou_prazo
                        and tcb["estado"] not in ["CONCLUIDA", "CANCELADA", "NÃO INICIADA", "AGUARDANDO"]
                    ):
                        ax.text(t, y_pos + 0.38, "▼", color="#E74C3C", ha="center", va="center", fontsize=9, zorder=6)
                        ax.vlines(t, ymin=y_pos - 0.38, ymax=y_pos + 0.38, color="#E74C3C", linewidth=1.5, zorder=4)

                    prev_tcbs[tid] = tcb

            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['bottom'].set_color('black')
            ax.spines['left'].set_color('black')
            ax.spines['bottom'].set_linewidth(1.2)
            ax.spines['left'].set_linewidth(1.2)

            ax.plot(1, 0, ">k", transform=ax.get_yaxis_transform(), clip_on=False)
            ax.plot(0, 1, "^k", transform=ax.get_xaxis_transform(), clip_on=False)

            ax.set_xlim(0, limite_x)
            ax.set_xticks(range(0, limite_x + 1))
            ax.tick_params(axis='x', labelsize=tamanho_fonte_x)
            ax.set_xlabel("t", loc="right", fontsize=12)

            ax.set_ylim(0.5, num_tasks + 0.5)
            ax.set_yticks(range(1, num_tasks + 1))
            ax.set_yticklabels(task_labels, fontsize=tamanho_fonte_y)

            ax.grid(True, axis='x', linestyle=':', color='gray', alpha=0.7, zorder=0)

            # Legenda vetorial no rodapé do SVG exportado
            legend_handles = [
                Patch(facecolor="#2ECC71", edgecolor="black", linewidth=1.2, label="Periódica (Executando)"),
                Patch(facecolor="#D6EAF8", edgecolor="#2E86C1", hatch="xxx", linewidth=1.8, linestyle="--", label="Servidor (Executando)"),
                Patch(facecolor="#FDEBD0", edgecolor="#D35400", hatch="...", linewidth=2.0, linestyle="-", label="Aperiódica/Esporádica (Executando)"),
                Patch(facecolor="white", edgecolor="black", linewidth=1.2, label="Pronta"),
                Patch(facecolor="#555555", edgecolor="black", hatch="///", label="Suspensa"),
            ]
            ax.legend(
                handles=legend_handles,
                loc="upper center",
                bbox_to_anchor=(0.5, -0.14),
                ncol=5,
                frameon=True,
                fontsize=max(7, tamanho_fonte_x)
            )

            export_fig.tight_layout()
            export_fig.savefig(file_path, format='svg', bbox_inches='tight')

            QMessageBox.information(self, "Exportação Concluída", f"O diagrama foi exportado para:\n{file_path}")

        except Exception as e:
            QMessageBox.critical(self, "Erro na Exportação", f"Erro: {str(e)}")