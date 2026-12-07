from typing import Dict, Any, List
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, 
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, 
    QPushButton, QLineEdit, QSpinBox
)
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from core.tcb import TaskControlBlock


class TasksPage(QWidget):
    """página de gerenciamento, exibição, criação e edição de tarefas e servidores"""

    # sinal que carrega 2 strings e é ativo quando o usuário muda o estado de um task
    manual_state_change = Signal(str, str)  # str1 = id e str2 = novo estado
    add_task_requested = Signal(dict)  # sinal, ativa ao clicar o botão de adicionar tarefa, passa o dicionário de info da nova task
    # sinal ativo quando muda as propriedades de uma tarefa
    task_properties_changed = Signal(str, dict)  # str1 = id, e dicionário de infos da tarefa

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dynamic_task_count = 1  # serve para controle interno do número de id das tasks
        self.current_tcbs: List[TaskControlBlock] = []  # cria lista de tcbs vazia
        self.init_ui()  # chama o método que faz a montagem da interface visualmente

    # método que faz a construção dos elementos visuais da página
    def init_ui(self):
        # define um layout vertical e associa ele a tela, definindo o espaçamento externo de 15 pixels nas bordas
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)  # espaçamento entre elementos

        # cria um quadro contornado com título na borda superior
        tcb_box = QGroupBox("Blocos de Controle de Tarefa e Servidores (TCB)")
        tcb_layout = QVBoxLayout(tcb_box)  # define o layout interno do tcb_box

        # cria tabela interativa, reserva 10 colunas, uma pra cada informação da tcb (agora incluindo o tipo)
        self.table_tcb = QTableWidget()
        self.table_tcb.setColumnCount(10)
        self.table_tcb.setHorizontalHeaderLabels([
            "ID", "Tipo", "Estado Atual", "CPU", "Ingresso",
            "Duração / Cap.", "Período", "Próx. Release", "Prazo Absoluto", "Execuções"
        ])
        # faz com que as 10 colunas ajustem o tamanho automaticamente pra não ficar feio
        self.table_tcb.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tcb_layout.addWidget(self.table_tcb)
        layout.addWidget(tcb_box, 1)  # insere no tcb_box

        # layout de inserir tarefa ou servidor em tempo de execução
        # cria uma caixa de agrupamento visual com o título e organiza em 2 linhas horizontais pra caber os campos novos
        add_box = QGroupBox("➕ Injetar Nova Tarefa / Servidor em Tempo de Execução")
        add_main_layout = QVBoxLayout(add_box)
        add_main_layout.setSpacing(6)  # espaçamento entre a linha de cima e a de baixo

        row1_add = QHBoxLayout()  # primeira linha: tipo, servidor, id, cor e eventos
        row2_add = QHBoxLayout()  # segunda linha: duração/capacidade, período, prazo e botão de injetar

        # menuzinho pra escolher se vai injetar tarefa periódica, aperiódica, esporádica ou servidor
        row1_add.addWidget(QLabel("Tipo:"))
        self.combo_add_type = QComboBox()
        self.combo_add_type.addItems(["PERIODICA", "APERIODICA", "ESPORADICA", "SERVIDOR"])
        self.combo_add_type.currentTextChanged.connect(self._on_add_type_changed)  # ajusta os campos conforme o tipo escolhido
        row1_add.addWidget(self.combo_add_type)

        # menuzinho pro tipo de servidor (só fica liberado quando o tipo acima for SERVIDOR)
        row1_add.addWidget(QLabel("Servidor:"))
        self.combo_add_server_type = QComboBox()
        self.combo_add_server_type.addItems(["BS", "PS", "DS", "SS"])
        self.combo_add_server_type.setEnabled(False)  # começa travado porque o padrão é PERIODICA
        row1_add.addWidget(self.combo_add_server_type)

        # campo para digitar o id da nova tarefa, começa na TD1 por padrão e tem tamanho visual de 55 pixels, fixo
        row1_add.addWidget(QLabel("ID:"))
        self.txt_id = QLineEdit("TD1")
        self.txt_id.setFixedWidth(55)
        row1_add.addWidget(self.txt_id)

        # campo da cor
        row1_add.addWidget(QLabel("Cor (Hex):"))
        self.txt_color = QLineEdit("E74C3C")  # valor padrão inicial
        self.txt_color.setFixedWidth(65)  # tamanho fixo do elemento visual
        row1_add.addWidget(self.txt_color)

        # campo de eventos para tarefas esporádicas (ex: tempos de chegada separados por ;)
        row1_add.addWidget(QLabel("Eventos:"))
        self.txt_eventos = QLineEdit("-")
        self.txt_eventos.setPlaceholderText("ex: 2;6;11")
        self.txt_eventos.setFixedWidth(100)
        self.txt_eventos.setEnabled(False)  # só habilita se escolher ESPORADICA
        row1_add.addWidget(self.txt_eventos)
        row1_add.addStretch(1)  # empurra os itens da linha 1 pra esquerda

        # campo de duração (ou capacidade, se for servidor) com alcance entre -10 e 100 (deixamos negativo para demonstrar avisos visuais)
        self.lbl_add_duracao = QLabel("Duração:")
        row2_add.addWidget(self.lbl_add_duracao)
        self.spin_duracao = QSpinBox()
        self.spin_duracao.setRange(-10, 100)
        self.spin_duracao.setValue(2)  # valor padrão inicial
        row2_add.addWidget(self.spin_duracao)

        # campo de período com alcance entre -10 e 200 (permite <= 0 para testar a rejeição)
        row2_add.addWidget(QLabel("Período:"))
        self.spin_periodo = QSpinBox()
        self.spin_periodo.setRange(-10, 200)
        self.spin_periodo.setValue(10)
        row2_add.addWidget(self.spin_periodo)

        # campo de prazo relativo
        row2_add.addWidget(QLabel("Prazo:"))
        self.spin_prazo = QSpinBox()
        self.spin_prazo.setRange(-10, 200)
        self.spin_prazo.setValue(4)  # valor padrão inicial
        row2_add.addWidget(self.spin_prazo)

        row2_add.addStretch(1)  # separa os campos numéricos do botão na direita

        # botão que salva a tarefa nova, com titulozinho, conecta a função que executa sua funcionalidade
        btn_add = QPushButton("Injetar Tarefa")
        btn_add.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 5px 12px;")
        btn_add.clicked.connect(self.on_add_task_clicked)
        row2_add.addWidget(btn_add)

        # junta as duas linhas dentro da caixa de injeção
        add_main_layout.addLayout(row1_add)
        add_main_layout.addLayout(row2_add)
        layout.addWidget(add_box)

        # cria uma caixa de agrupamento visual com o título e bota o layout interno como horizontal
        edit_box = QGroupBox("Alterar Características da Tarefa / Servidor")
        edit_layout = QHBoxLayout(edit_box)

        # menuzinho com id das tarefas existentes listados
        edit_layout.addWidget(QLabel("Selecionar:"))
        self.combo_edit_task = QComboBox()
        self.combo_edit_task.currentIndexChanged.connect(self.on_edit_task_selected)  # sempre que muda a tarefa selecionada, recarrega os outros dados
        edit_layout.addWidget(self.combo_edit_task)

        # duração da tarefa (muda o texto pra "Capacidade:" quando seleciona um servidor)
        self.lbl_edit_duracao = QLabel("Duração:")
        edit_layout.addWidget(self.lbl_edit_duracao)
        self.spin_edit_duracao = QSpinBox()
        self.spin_edit_duracao.setRange(-10, 200)
        edit_layout.addWidget(self.spin_edit_duracao)

        # período
        edit_layout.addWidget(QLabel("Período:"))
        self.spin_edit_periodo = QSpinBox()
        self.spin_edit_periodo.setRange(-10, 200)
        edit_layout.addWidget(self.spin_edit_periodo)

        # prazo
        edit_layout.addWidget(QLabel("Prazo:"))
        self.spin_edit_prazo = QSpinBox()
        self.spin_edit_prazo.setRange(-10, 200)
        edit_layout.addWidget(self.spin_edit_prazo)

        # campo de eventos para editar os tempos de disparo de tarefas esporádicas
        edit_layout.addWidget(QLabel("Eventos:"))
        self.txt_edit_eventos = QLineEdit("-")
        self.txt_edit_eventos.setFixedWidth(90)
        edit_layout.addWidget(self.txt_edit_eventos)

        # cor, com tamanho visual fixo de 65 pixels
        edit_layout.addWidget(QLabel("Cor (Hex):"))
        self.txt_edit_color = QLineEdit()
        self.txt_edit_color.setFixedWidth(65)
        edit_layout.addWidget(self.txt_edit_color)

        # botão que liga o sinal, que emite as alterações na tarefa para a função
        btn_save_edit = QPushButton("💾 Salvar Alterações")
        btn_save_edit.setStyleSheet("background-color: #D35400; color: white; font-weight: bold; padding: 5px 10px;")  # define cor, fonte, ...
        btn_save_edit.clicked.connect(self.on_save_edit_clicked)  # conecta o botão a função
        edit_layout.addWidget(btn_save_edit)
        layout.addWidget(edit_box)

        # layout visual painel de modificação dos estados
        debug_box = QGroupBox("Painel de Modificação Manual de Estado")
        debug_layout = QHBoxLayout(debug_box)

        # igual aos combobox dos últimos layouts
        debug_layout.addWidget(QLabel("Selecionar Tarefa:"))
        self.combo_select_task = QComboBox()
        debug_layout.addWidget(self.combo_select_task)

        # mostra texto junto com o lugar onde seleciona o estado que se quer pôr na tarefa
        debug_layout.addWidget(QLabel("Novo Estado:"))
        self.combo_new_state = QComboBox()
        self.combo_new_state.addItems(["PRONTA", "SUSPENSA", "CANCELADA"])
        debug_layout.addWidget(self.combo_new_state)

        # botão que chama a função que tem essa funcionalidade implementada, definindo configs visuais
        self.btn_apply = QPushButton("✏️ Modificar Estado")
        self.btn_apply.setStyleSheet("background-color: #007ACC; color: white; font-weight: bold;")
        self.btn_apply.clicked.connect(self.on_apply_clicked)
        debug_layout.addWidget(self.btn_apply)
        debug_layout.addStretch(1)
        layout.addWidget(debug_box)

        # chama uma vez no início pra deixar os campos da caixa de injeção travados/liberados do jeito certo
        self._on_add_type_changed(self.combo_add_type.currentText())

    # método chamado quando muda o tipo no formulário de injeção, travando os campos que não fazem sentido pra aquele tipo
    def _on_add_type_changed(self, tipo: str):
        is_server = (tipo == "SERVIDOR")
        is_sporadic = (tipo == "ESPORADICA")
        is_aperiodic = (tipo == "APERIODICA")

        # só libera escolha de servidor se for SERVIDOR, e eventos só se for ESPORADICA
        self.combo_add_server_type.setEnabled(is_server)
        self.txt_eventos.setEnabled(is_sporadic)
        if not is_sporadic:
            self.txt_eventos.setText("-")  # limpa eventos quando não for esporádica

        # troca o rótulo de duração pra capacidade quando for servidor
        self.lbl_add_duracao.setText("Capacidade:" if is_server else "Duração:")
        # aperiódica e esporádica não usam período; servidor não usa prazo
        self.spin_periodo.setEnabled(not (is_aperiodic or is_sporadic))
        self.spin_prazo.setEnabled(not is_server)

        # ajusta os valores padrão automaticamente pra evitar lixo nos campos travados
        if is_sporadic:
            self.spin_periodo.setValue(-1)
        elif is_aperiodic:
            self.spin_periodo.setValue(0)
        elif self.spin_periodo.value() <= 0:
            self.spin_periodo.setValue(10)

        if is_server:
            self.spin_prazo.setValue(0)

    # método auxiliar que devolve um texto bonitinho pro tipo da entidade aparecer na tabela
    @staticmethod
    def _format_tipo(tcb: TaskControlBlock) -> str:
        tipo_entidade = getattr(tcb, "tipo_entidade", "PERIODICA")  # se não tiver o atributo, assume periódica
        tipo_servidor = getattr(tcb, "tipo_servidor", None)

        if tipo_entidade == "SERVIDOR":
            return f"Servidor [{tipo_servidor}]" if tipo_servidor else "Servidor"
        if tipo_entidade == "APERIODICA":
            return "Aperiódica"
        if tipo_entidade == "ESPORADICA":
            return "Esporádica"
        return "Periódica"

    # método que pega os dados digitados, limpa e prepara a interface pra próxima task
    def on_add_task_clicked(self):
        tipo = self.combo_add_type.currentText()
        is_server = (tipo == "SERVIDOR")
        is_sporadic = (tipo == "ESPORADICA")
        is_aperiodic = (tipo == "APERIODICA")

        if is_sporadic:
            periodo = -1
        elif is_aperiodic:
            periodo = 0
        else:
            periodo = self.spin_periodo.value()

        # pega os valores dos dados recebidos, limpa espaços brancos em texto e já manda os campos de tipo/servidor/eventos
        task_data = {
            "id": self.txt_id.text().strip() or f"TD{self.dynamic_task_count}",
            "color": self.txt_color.text().strip() or "E74C3C",
            "duracao": self.spin_duracao.value(),
            "periodo": periodo,
            "prazo": periodo if is_server else self.spin_prazo.value(),
            "eventos": self.txt_eventos.text().strip() if is_sporadic else "-",
            "tipo_entidade": tipo,
            "is_server": is_server,
            "tipo_servidor": self.combo_add_server_type.currentText() if is_server else None,
        }

        self.dynamic_task_count += 1  # incrementa variável interna do num de tarefas
        self.txt_id.setText(f"TD{self.dynamic_task_count}")  # atualiza automaticamente a contagem do id, assim adiciono a 1 e já atualiza pra poder adicionar a 2
        self.add_task_requested.emit(task_data)  # manda as informações pro sinal pro motor da sim, que instancia uma tcb nova

    # método chamado ao selecionar uma tarefa diferente em uma combobox, que basicamente atualiza as infos com as corretas da tcb
    def on_edit_task_selected(self):
        selected_id = self.combo_edit_task.currentText()  # vê o id selecionado
        tcb = next((t for t in self.current_tcbs if t.id == selected_id), None)  # procura pelo id da tcb na lista
        if not tcb:
            return

        # identifica o tipo da tcb selecionada pra travar ou liberar os campos de edição certos
        tipo_entidade = getattr(tcb, "tipo_entidade", "PERIODICA")
        is_server = getattr(tcb, "is_server", False)
        is_sporadic = (tipo_entidade == "ESPORADICA")
        is_aperiodic = (tipo_entidade == "APERIODICA")

        self.lbl_edit_duracao.setText("Capacidade:" if is_server else "Duração:")
        self.spin_edit_periodo.setEnabled(not (is_aperiodic or is_sporadic))
        self.spin_edit_prazo.setEnabled(not is_server)
        self.txt_edit_eventos.setEnabled(is_sporadic)

        # preenche os campos corretamente com os valores da tcb
        self.txt_edit_color.setText(tcb.color)
        cap_or_dur = getattr(tcb, "capacidade_max", tcb.duracao_total) if is_server else tcb.duracao_total
        self.spin_edit_duracao.setValue(cap_or_dur)
        self.spin_edit_periodo.setValue(tcb.periodo)
        self.spin_edit_prazo.setValue(tcb.prazo_relativo)

        # se for esporádica, junta os eventos absolutos separados por ponto e vírgula
        eventos_abs = getattr(tcb, "eventos_absolutos", [])
        if is_sporadic and eventos_abs:
            self.txt_edit_eventos.setText(";".join(str(e) for e in eventos_abs))
        else:
            self.txt_edit_eventos.setText("-")

    # método acionado ao salvar alterações, pega as informações novas e envia ao motor pelo sinal task_properties_changed
    def on_save_edit_clicked(self):
        # pega o id atual na combo box, se estiver vazio retorna
        task_id = self.combo_edit_task.currentText()
        if not task_id:
            return

        # novos parâmetros colocados pelo usuário na interface
        new_params = {
            "color": self.txt_edit_color.text().strip(),
            "duracao": self.spin_edit_duracao.value(),
            "periodo": self.spin_edit_periodo.value(),
            "prazo": self.spin_edit_prazo.value(),
            "eventos": self.txt_edit_eventos.text().strip() or "-",
        }
        # emite sinal pro motor, passando id e os parâmetros novos
        self.task_properties_changed.emit(task_id, new_params)

    # ativado quando muda o estado da tarefa, e basicamente pega o estado selecionado pra task selecionada e emite um sinal com essas infos pro motor
    def on_apply_clicked(self):
        task_id = self.combo_select_task.currentText()
        new_state = self.combo_new_state.currentText()
        if task_id and new_state:
            self.manual_state_change.emit(task_id, new_state)

    # método que atualiza a interface da tabela a cada tick, preservando alterações feitas pelo usuário
    # suas entradas são a instancia da classe, e as informações do tick atual por meio do dicionário
    def render_state(self, state: Dict[str, Any]):
        if not state:  # proteção caso o snapshot venha vazio
            return

        # pega lista de tcbs, se não tiver retorna lista vazia
        tcbs: List[TaskControlBlock] = state.get("tcbs", [])
        self.current_tcbs = tcbs
        # define o número de linhas da tabela com base no número de tarefas
        self.table_tcb.setRowCount(len(tcbs))

        # antes de atualizar a página salva qual tarefa tinha sido selecionada na modificação de elementos e estado, para evitar resseleção
        current_state_selection = self.combo_select_task.currentText()
        current_edit_selection = self.combo_edit_task.currentText()

        # silencia sinais e eventos do Qt para evitar que as caixas fiquem vazias visualmente em qualquer momento
        self.combo_select_task.blockSignals(True)
        self.combo_edit_task.blockSignals(True)

        # limpa os itens dos menus antes de repopular
        self.combo_select_task.clear()
        self.combo_edit_task.clear()

        # define a cor do texto para cada estado de tarefa possível
        status_colors = {
            "PRONTA": "#F1C40F",
            "EXECUTANDO": "#2ECC71",
            "SUSPENSA": "#E67E22",
            "CONCLUIDA": "#95A5A6",
            "CANCELADA": "#E74C3C",
            "AGUARDANDO": "#3498DB",
            "NÃO INICIADA": "#7F8C8D",
        }

        # define a cor do texto para cada tipo de entidade na tabela
        type_colors = {
            "PERIODICA": "#ECF0F1",
            "APERIODICA": "#3498DB",
            "ESPORADICA": "#1ABC9C",
            "SERVIDOR": "#9B59B6",
        }

        # loop que percorre a lista de tcbs
        for row, tcb in enumerate(tcbs):
            # atribui o valor de id para cada combo box com base na lista atual
            self.combo_select_task.addItem(tcb.id)
            self.combo_edit_task.addItem(tcb.id)

            tipo_entidade = getattr(tcb, "tipo_entidade", "PERIODICA")
            is_server = getattr(tcb, "is_server", False)

            # preenche a primeira célula com a string do id
            self.table_tcb.setItem(row, 0, QTableWidgetItem(tcb.id))

            # preenche a segunda célula com o tipo da tarefa/servidor e pinta na cor correspondente
            item_tipo = QTableWidgetItem(self._format_tipo(tcb))
            item_tipo.setForeground(QColor(type_colors.get(tipo_entidade, "#FFFFFF")))
            self.table_tcb.setItem(row, 1, item_tipo)

            # preenche o estado atual com a cor certa
            item_status = QTableWidgetItem(tcb.estado)
            item_status.setForeground(QColor(status_colors.get(tcb.estado, "#FFFFFF")))
            self.table_tcb.setItem(row, 2, item_status)

            # aloca cada tarefa que estava em uma cpu na cpu correta (e se for servidor atendendo alguém, mostra quem ele tá atendendo)
            if tcb.cpu_alocada is not None:
                cpu_text = f"CPU #{tcb.cpu_alocada:02d}"
                atendida_id = getattr(tcb, "tarefa_atendida_id", None)
                if is_server and atendida_id:
                    cpu_text += f" (→{atendida_id})"
            else:
                cpu_text = "-"
            self.table_tcb.setItem(row, 3, QTableWidgetItem(cpu_text))

            # atribui o ingresso na célula
            self.table_tcb.setItem(row, 4, QTableWidgetItem(str(tcb.ingresso)))

            # se for servidor mostra a capacidade restante/máxima, senão mostra a duração restante/total
            if is_server:
                cap_rest = getattr(tcb, "capacidade_restante", getattr(tcb, "capacidade_atual", tcb.duracao_restante))
                cap_max = getattr(tcb, "capacidade_max", getattr(tcb, "capacidade", tcb.duracao_total))
                dur_text = f"Cap: {cap_rest} / {cap_max}"
            else:
                dur_text = f"{tcb.duracao_restante} / {tcb.duracao_total}"
            self.table_tcb.setItem(row, 5, QTableWidgetItem(dur_text))

            # período (mostra "-" quando não se aplica, como em aperiódicas e esporádicas)
            periodo_text = str(tcb.periodo) if tcb.periodo and tcb.periodo > 0 else "-"
            self.table_tcb.setItem(row, 6, QTableWidgetItem(periodo_text))

            # próximo release (aperiódica não tem release periódico, então fica "-")
            if tipo_entidade == "APERIODICA" or tcb.proximo_release is None:
                release_text = "-"
            else:
                release_text = str(tcb.proximo_release)
            self.table_tcb.setItem(row, 7, QTableWidgetItem(release_text))

            # prazo absoluto (servidores ou tarefas sem prazo mostram "-")
            if is_server or getattr(tcb, "prazo_relativo", 0) <= 0 or tcb.prazo_absoluto is None:
                prazo_text = "-"
            else:
                prazo_text = str(tcb.prazo_absoluto)
            self.table_tcb.setItem(row, 8, QTableWidgetItem(prazo_text))

            # execuções concluídas (servidor não conta execuções; se não tiver limite, mostra só o total concluído)
            if is_server:
                exec_text = "-"
            elif tcb.limite_execucoes:
                exec_text = f"{tcb.execucoes_concluidas} / {tcb.limite_execucoes}"
            else:
                exec_text = str(tcb.execucoes_concluidas)
            self.table_tcb.setItem(row, 9, QTableWidgetItem(exec_text))

        idx_state = self.combo_select_task.findText(current_state_selection)  # procura onde ta a tarefa no menu de estado
        if idx_state >= 0:  # confere se a tarefa ainda ta na lista
            self.combo_select_task.setCurrentIndex(idx_state)  # devolve a seleção pra tarefa
        self.combo_select_task.blockSignals(False)  # destrava os sinais desse menu

        idx_edit = self.combo_edit_task.findText(current_edit_selection)  # procura a tarefa no menu de edição
        if idx_edit >= 0:  # vê se a tarefa ainda existe nesse tick
            self.combo_edit_task.setCurrentIndex(idx_edit)  # marca a tarefa de novo
        elif self.combo_edit_task.count() > 0:  # se a tarefa sumiu mas tem outras na fila
            self.combo_edit_task.setCurrentIndex(0)  # seleciona a primeira que aparecer

        self.combo_edit_task.blockSignals(False)  # destrava os sinais do menu de edição
        self.on_edit_task_selected()  # puxa os dados novos pra tela
