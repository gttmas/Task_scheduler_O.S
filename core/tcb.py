import copy
import re


class TaskControlBlock:
    """Bloco de controle de tarefas e servidores para a simulação."""

    def __init__(self, task_data: dict):
        # Parâmetros fixos
        self.id = str(task_data["id"]).strip()
        self.color = str(task_data.get("color", "FF5733")).strip().lstrip("#").upper()
        self.ingresso = int(task_data["ingresso"])
        self.duracao_total = int(task_data["duracao"])
        self.periodo = int(task_data["periodo"])
        self.prazo_relativo = int(task_data["prazo"])
        self.eventos = str(task_data.get("eventos", "-")).strip()

        # Classificação da entidade
        self.tipo_servidor = self._detectar_tipo_servidor(self.id)
        if self.tipo_servidor:
            self.tipo_entidade = "SERVIDOR"
        elif self.periodo == 0:
            self.tipo_entidade = "APERIODICA"
        elif self.periodo < 0:
            self.tipo_entidade = "ESPORADICA"
        else:
            self.tipo_entidade = "PERIODICA"

        # Controle específico de esporádicas (período negativo)
        self.tempo_min_entre_chegadas = abs(self.periodo) if self.tipo_entidade == "ESPORADICA" else 0
        self.eventos_absolutos = self._parse_eventos_esporadicos()
        self.proximo_evento_idx = 0
        # Fila de instâncias ativas/pendentes: [{"release": int, "prazo_absoluto": int}, ...]
        self.instancias_pendentes: list[dict] = []

        # Controle específico de servidores (BS, PS, DS, SS)
        self.capacidade_total = self.duracao_total if self.tipo_entidade == "SERVIDOR" else 0
        self.capacidade_restante = self.capacidade_total
        self.tarefa_atendida_id = None
        self.recargas_pendentes = []  # Lista de (tick_recarga, qtd) para Sporadic Server (SS)

        # Estado dinâmico inicial
        if self.tipo_entidade == "ESPORADICA":
            primeiro_release = self.eventos_absolutos[0] if self.eventos_absolutos else None
            self.proximo_release = primeiro_release
            self.estado = "PRONTA" if primeiro_release == 0 else "NÃO INICIADA"
            self.prazo_absoluto = (primeiro_release + self.prazo_relativo) if primeiro_release is not None else 0
        else:
            self.proximo_release = self.ingresso
            self.estado = "PRONTA" if self.ingresso == 0 else "NÃO INICIADA"
            self.prazo_absoluto = self.ingresso + self.prazo_relativo

        self.cpu_alocada = None
        self.duracao_restante = self.duracao_total

        # Histórico e limite
        self.execucoes_concluidas = 0
        if self.tipo_entidade == "APERIODICA":
            self.limite_execucoes = 1
        elif self.tipo_entidade == "ESPORADICA":
            self.limite_execucoes = len(self.eventos_absolutos)
        else:
            self.limite_execucoes = 10

    @staticmethod
    def _detectar_tipo_servidor(task_id: str):
        match = re.match(r"^(BS|PS|DS|SS)\d+$", task_id.upper())
        return match.group(1) if match else None

    def _parse_eventos_esporadicos(self) -> list[int]:
        if self.tipo_entidade != "ESPORADICA" or not self.eventos or self.eventos == "-":
            return []
        instantes = []
        for item in self.eventos.split(","):
            item = item.strip()
            if item:
                instantes.append(self.ingresso + int(item))
        return sorted(instantes)

    @property
    def is_server(self) -> bool:
        return self.tipo_entidade == "SERVIDOR"

    def clone(self):
        """Cria uma cópia isolada da TCB para registrar o tick atual."""
        new_tcb = TaskControlBlock.__new__(TaskControlBlock)
        new_tcb.__dict__ = copy.deepcopy(self.__dict__)
        return new_tcb