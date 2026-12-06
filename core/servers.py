class BaseServer:
    def __init__(self, server_type: str, capacity: int, period: int):
        self.server_type = server_type  # "BACKGROUND", "POLLING", "DEFERRABLE", "SPORADIC"
        self.capacity_max = capacity    # Cs
        self.capacity_current = capacity
        self.period = period            # Ts
        self.next_replenish = 0
        self.replenish_queue = []       # Lista de tuplas (tick_recarga, qtd) para o Sporadic Server
        self.active_aperiodic_id = None # Qual tarefa aperiódica o servidor está atendendo agora

    def is_eligible(self, aperiodic_queue: list) -> bool:
        """Define se o servidor deve competir na ready_queue neste tick."""
        return self.capacity_current > 0 and len(aperiodic_queue) > 0