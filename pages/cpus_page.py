from typing import List, Dict, Any, Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, 
    QScrollArea, QGridLayout, QFrame
)
from core import CPU


class CPUsPage(QWidget):
    """Página de Monitoramento das CPUs, Servidores e Filas."""
    
    def __init__(self, parent=None): # função padrão de inicialização da classe
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        """Função que inicia a interface da página de visualização das CPUs"""
        layout = QVBoxLayout(self) # definição da página de cpu no modo vertical
        layout.setContentsMargins(15, 15, 15, 15) # margens da página
        layout.setSpacing(12)

        # widget superior para dar um panorama geral de todos os processadores
        summary_box = QGroupBox("Métricas Globais dos Processadores")
        summary_layout = QHBoxLayout(summary_box) # itens lado a lado (Horizontal)
        summary_layout.setSpacing(24)

        # textos com os dados (são atualizados com o tempo)
        self.lbl_active_cpus = QLabel("CPUs Executando: 0 / 0")
        self.lbl_global_idle = QLabel("Tempo Total Ocioso/Desligado: 0 ticks")
        self.lbl_aperiodic_count = QLabel("Fila Aperiódica/Esporádica: 0")

        # destaques visuais das métricas
        self.lbl_global_idle.setStyleSheet("color: #D35400; font-weight: bold;")
        self.lbl_aperiodic_count.setStyleSheet("color: #3498DB; font-weight: bold;")

        # adiciona os textos no widget
        summary_layout.addWidget(self.lbl_active_cpus)
        summary_layout.addWidget(self.lbl_global_idle)
        summary_layout.addWidget(self.lbl_aperiodic_count)
        summary_layout.addStretch(1)

        # adiciona o widget superior na página
        layout.addWidget(summary_box)

        # widget central que guarda os retângulos (cartões) com informações de cada CPU
        cpus_box = QGroupBox("Estado dos Processadores (Cores)")
        cpus_box_layout = QVBoxLayout(cpus_box)

        # cria uma barra de rolagem para permitir a visualização de simulações com várias cpus
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()

        # QGridLayout é como uma tabela, com itens em linhas e colunas
        self.grid_cpus = QGridLayout(scroll_widget)
        self.grid_cpus.setSpacing(15)

        # adiciona o widget dos cartões de cpu na página
        scroll.setWidget(scroll_widget)
        cpus_box_layout.addWidget(scroll)
        layout.addWidget(cpus_box, 1)

        # widget inferior que mostra as filas globais (Prontos + Aperiódicas/Esporádicas)
        queue_box = QGroupBox("Filas Globais de Escalonamento")
        queue_layout = QVBoxLayout(queue_box)
        queue_layout.setSpacing(6)

        self.lbl_ready_queue = QLabel("Fila de Prontos (Periódicas / Servidores) (0): [ Vazia ]")
        self.lbl_ready_queue.setStyleSheet("font-family: monospace; font-size: 13px; color: #27AE60;")
        self.lbl_ready_queue.setWordWrap(True)

        self.lbl_aperiodic_queue = QLabel("Fila Aperiódica / Esporádica (Aguardando Servidor) (0): [ Vazia ]")
        self.lbl_aperiodic_queue.setStyleSheet("font-family: monospace; font-size: 13px; color: #3498DB;")
        self.lbl_aperiodic_queue.setWordWrap(True)

        queue_layout.addWidget(self.lbl_ready_queue)
        queue_layout.addWidget(self.lbl_aperiodic_queue)

        # adiciona o widget na página
        layout.addWidget(queue_box)

    @staticmethod
    def _format_entity_tag(tcb: Any) -> str:
        """Formata o identificador da tarefa/servidor com sua tag de tipo."""
        tipo_entidade = getattr(tcb, "tipo_entidade", "PERIODICA")
        tipo_servidor = getattr(tcb, "tipo_servidor", None)

        if tipo_entidade == "SERVIDOR" and tipo_servidor:
            return f"{tcb.id}[{tipo_servidor}]"
        if tipo_entidade == "APERIODICA":
            return f"{tcb.id}[AP]"
        if tipo_entidade == "ESPORADICA":
            return f"{tcb.id}[ESP]"
        return tcb.id

    def render_state(self, state: Dict[str, Any]):
        """Renderiza as CPUs e as Filas com base no snapshot do motor.
         Parâmetro: Dicionário com as informações do estado atual da simulação"""

        if not state:
            return

        # pega as listas do dicionário de estado
        cpus_list: List[CPU] = state.get("cpus", [])
        ready_queue = state.get("ready_queue", [])
        aperiodic_queue = state.get("aperiodic_queue", [])
        tcbs = state.get("tcbs", [])

        # mapa rápido de id -> TCB para consultar detalhes da tarefa/servidor em cada CPU
        tcb_by_id = {tcb.id: tcb for tcb in tcbs}

        # apaga os cartões de CPU desenhados na chamada anterior para não sobrepor
        while self.grid_cpus.count():
            item = self.grid_cpus.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        # cálculo das métricas globais
        total_cpus = len(cpus_list)
        active_cpus = sum(1 for c in cpus_list if c.status == CPU.STATUS_EXECUTANDO)
        total_idle = sum(c.idle_ticks for c in cpus_list)

        # atualiza os valores do widget superior com os valores no tick atual
        self.lbl_active_cpus.setText(f"CPUs Executando: {active_cpus} / {total_cpus}")
        self.lbl_global_idle.setText(f"Tempo Total Ocioso/Desligado: {total_idle} ticks")
        self.lbl_aperiodic_count.setText(f"Fila Aperiódica/Esporádica: {len(aperiodic_queue)}")

        # ---------------------------------- define o espaço para desenhar os cartões de cpu ----------------------------------

        # se tiver 3 ou mais CPUs, divide em 3 colunas. Se tiver menos, usa equivalente à quantidade.
        cols = 3 if total_cpus >= 3 else max(1, total_cpus)

        for i, cpu in enumerate(cpus_list):
            current_tcb = tcb_by_id.get(cpu.current_task_id) if cpu.current_task_id else None
            card = self.create_cpu_card(cpu, current_tcb)
            self.grid_cpus.addWidget(card, i // cols, i % cols)

        # --------------------------------------------- atualiza a fila de prontos -------------------------------------------

        if ready_queue:
            ready_tags = [self._format_entity_tag(tcb) for tcb in ready_queue]
            self.lbl_ready_queue.setText(
                f"Fila de Prontos (Periódicas / Servidores) ({len(ready_tags)}): [ {', '.join(ready_tags)} ]"
            )
        else:
            self.lbl_ready_queue.setText("Fila de Prontos (Periódicas / Servidores) (0): [ Vazia ]")

        # ----------------------------------- atualiza a fila de aperiódicas / esporádicas -----------------------------------

        if aperiodic_queue:
            ap_tags = [self._format_entity_tag(tcb) for tcb in aperiodic_queue]
            self.lbl_aperiodic_queue.setText(
                f"Fila Aperiódica / Esporádica (Aguardando Servidor) ({len(ap_tags)}): [ {', '.join(ap_tags)} ]"
            )
        else:
            self.lbl_aperiodic_queue.setText(
                "Fila Aperiódica / Esporádica (Aguardando Servidor) (0): [ Vazia ]"
            )

        # --------------------------------------------------------------------------------------------------------------------

    def create_cpu_card(self, cpu: CPU, current_tcb: Optional[Any] = None) -> QFrame:
        """Cria o cartão com os dados da CPU para mostrar na página.
         Parâmetros: Objeto CPU e TCB da tarefa/servidor em execução (se houver)
         Retorna: O cartão da CPU"""

        # cria o cartão
        card = QFrame()
        card.setFrameShape(QFrame.StyledPanel)

        # dicionário de cores para os possíveis status da CPU
        status_colors = {
            CPU.STATUS_EXECUTANDO: "#2ECC71",
            CPU.STATUS_DESLIGADA:  "#F1C40F",
        }

        # segurança: caso seja um estado inexistente/inválido, pinta de branco
        status_color = status_colors.get(cpu.status, "#FFFFFF")

        # define o estilo do cartão (fundo escuro, borda arredondada)
        card.setStyleSheet("""
            QFrame {
                background-color: #2D2D30; border: 1px solid #3F3F46; border-radius: 6px; padding: 10px;
            }
        """)

        # define o layout do cartão como vertical
        card_layout = QVBoxLayout(card)

        # label com o título do cartão (número da CPU)
        lbl_header = QLabel(f"<b>PROCESSADOR CPU #{cpu.cpu_id:02d}</b>")
        lbl_header.setStyleSheet("color: #007ACC; font-size: 14px;")

        # label com o status atual da CPU
        lbl_status = QLabel(f"Status: <b style='color: {status_color};'>{cpu.status}</b>")

        # monta as informações da tarefa ou servidor em execução
        is_server = getattr(current_tcb, "is_server", False) if current_tcb else False

        if current_tcb and is_server:
            tipo_srv = getattr(current_tcb, "tipo_servidor", "SRV")
            atendida_id = getattr(current_tcb, "tarefa_atendida_id", None)
            lbl_task = QLabel(f"Servidor Ativo: <b style='color: #9B59B6;'>{current_tcb.id} [{tipo_srv}]</b>")

            if atendida_id:
                lbl_detail = QLabel(f"Atendendo: <b style='color: #3498DB;'>{atendida_id}</b>")
            else:
                lbl_detail = QLabel("Atendendo: <span style='color: #AAAAAA;'>Nenhuma</span>")

            # exibe capacidade restante se o TCB do servidor expor esse atributo
            cap_rest = getattr(current_tcb, "capacidade_restante", getattr(current_tcb, "capacidade_atual", None))
            cap_max = getattr(current_tcb, "capacidade_max", getattr(current_tcb, "capacidade", None))
            lbl_cap = (
                QLabel(f"Capacidade: <b>{cap_rest} / {cap_max}</b>")
                if cap_rest is not None and cap_max is not None
                else None
            )
        else:
            task_label = self._format_entity_tag(current_tcb) if current_tcb else (cpu.current_task_id or "Nenhuma")
            lbl_task = QLabel(f"Tarefa Atual: <b>{task_label}</b>")
            lbl_detail = QLabel("Atendendo: <span style='color: #777777;'>—</span>")
            lbl_cap = None

        lbl_idle = QLabel(f"Tempo Ocioso/Desligado: <b>{cpu.idle_ticks}</b> ticks")

        # adiciona os textos ao widget do cartão da CPU
        card_layout.addWidget(lbl_header)
        card_layout.addWidget(lbl_status)
        card_layout.addWidget(lbl_task)
        card_layout.addWidget(lbl_detail)
        if lbl_cap:
            card_layout.addWidget(lbl_cap)
        card_layout.addWidget(lbl_idle)

        # retorna o cartão da CPU
        return card