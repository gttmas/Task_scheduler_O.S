from typing import List, Callable, Dict, Tuple, Optional
from core.tcb import TaskControlBlock
from core.cpu import CPU

# funções dos algoritmos
# para tuplas em python valores menores indicam maior prioridade

def get_rm_priority_key(tcb: TaskControlBlock, is_running: bool = False) -> Tuple:
    """
    rate monotonic (RM) + critérios estritos de desempate
    critério do algoritmo: menor período
    """
    # Background Server (BS) tem sempre a menor prioridade do sistema (1 > 0)
    bg_tier = 1 if (tcb.is_server and tcb.tipo_servidor == "BS") else 0

    # Atribui 0 para tarefas em execução e 1 para tarefas na fila.
    # Como números menores têm maior prioridade, isso garante o desempate
    running_affinity = 0 if (is_running or tcb.estado == "EXECUTANDO") else 1

    return (
        bg_tier,                #  0 = periódicas e servidores PS/DS/SS | 1 = Background Server
        tcb.periodo,            #  Menor período = maior prioridade
        running_affinity,       #  Desempate 1: Prioriza tarefa já em execução
        tcb.prazo_absoluto,     #  Desempate 2: Menor prazo absoluto
        tcb.ingresso,           #  Desempate 3: Instante de ingresso
        tcb.duracao_total,      #  Desempate 4: Menor duração total
        tcb.id                  #  Desempate 5: ID único
    )


def get_edf_priority_key(tcb: TaskControlBlock, is_running: bool = False) -> Tuple:
    """
    earliest deadline first (EDF) + critérios estritos de desempate
    critério do algoritmo: menor prazo absoluto
    """
    # Background Server (BS) tem sempre a menor prioridade do sistema (1 > 0)
    bg_tier = 1 if (tcb.is_server and tcb.tipo_servidor == "BS") else 0
    running_affinity = 0 if (is_running or tcb.estado == "EXECUTANDO") else 1

    return (
        bg_tier,                #  0 = periódicas e servidores PS/DS/SS | 1 = Background Server
        tcb.prazo_absoluto,     #  Algoritmo EDF: Menor prazo absoluto
        running_affinity,       #  Desempate 1: Prioriza tarefa já em execução
        tcb.ingresso,           #  Desempate 2: Instante de ingresso
        tcb.duracao_total,      #  Desempate 3: Menor duração total
        tcb.id                  #  Desempate 4: ID único
    )


# dicionário de algoritmos, funciona como um hash map, mas pode mapear funções
SCHEDULER_REGISTRY: Dict[str, Callable[[TaskControlBlock, bool], Tuple]] = {
    "RM": get_rm_priority_key,
    "EDF": get_edf_priority_key,
}


class RealTimeScheduler:
    """
    classe responsável por receber os dados de entrada (TCBs, CPUs, Fila, Tick)
    e fazer a alocação e preempção usando o algoritmo selecionado.
    """

    @staticmethod
    def register_algorithm(name: str, priority_func: Callable[[TaskControlBlock, bool], Tuple]):
        """Permite cadastrar dinamicamente novos algoritmos sem alterar a classe."""
        SCHEDULER_REGISTRY[name.upper().strip()] = priority_func

    @staticmethod
    def _devolver_tarefa_servidor(
        server: TaskControlBlock,
        tcb_map: Dict[str, TaskControlBlock],
        aperiodic_queue: List[TaskControlBlock]
    ) -> None:
        """Se o servidor estava atendendo uma tarefa, devolve ela para o início da fila aperiódica."""
        if server.tarefa_atendida_id is not None and server.tarefa_atendida_id in tcb_map:
            ap_task = tcb_map[server.tarefa_atendida_id]
            if ap_task.estado not in ["CONCLUIDA", "CANCELADA", "SUSPENSA"]:
                ap_task.estado = "PRONTA"
                ap_task.cpu_alocada = None
                aperiodic_queue.insert(0, ap_task)
        server.tarefa_atendida_id = None

    @staticmethod
    def _processar_recargas_servidor(server: TaskControlBlock, current_tick: int) -> None:
        """Atualiza a capacidade restante do servidor de acordo com seu tipo (BS, PS, DS, SS)."""
        tipo = server.tipo_servidor

        if tipo == "BS":
            # Background Server não tem orçamento limitado
            return

        if tipo in ("PS", "DS"):
            # Recarrega no início de cada período do servidor
            if server.periodo > 0 and current_tick >= server.proximo_release:
                ultimo_release = server.proximo_release
                while server.proximo_release <= current_tick:
                    ultimo_release = server.proximo_release
                    server.proximo_release += server.periodo

                server.capacidade_restante = server.capacidade_total
                server.duracao_restante = server.capacidade_restante
                prazo_base = server.prazo_relativo if server.prazo_relativo > 0 else server.periodo
                server.prazo_absoluto = ultimo_release + prazo_base

        elif tipo == "SS":
            # Sporadic Server: aplica recargas pendentes agendadas para <= current_tick
            # Espera itens no formato (tick_recarga, quantidade)
            restantes = []
            for tick_recarga, quantidade in server.recargas_pendentes:
                if tick_recarga <= current_tick:
                    server.capacidade_restante = min(
                        server.capacidade_total,
                        server.capacidade_restante + quantidade
                    )
                else:
                    restantes.append((tick_recarga, quantidade))
            server.recargas_pendentes = restantes
            server.duracao_restante = server.capacidade_restante

            # Evita prazo absoluto defasado no EDF quando o SS volta a ficar elegível
            if server.estado != "EXECUTANDO" and server.prazo_absoluto <= current_tick:
                prazo_base = server.prazo_relativo if server.prazo_relativo > 0 else server.periodo
                server.prazo_absoluto = current_tick + prazo_base

    @staticmethod
    def run(
        tcbs: List[TaskControlBlock],
        cpus: List[CPU],
        ready_queue: List[TaskControlBlock],
        current_tick: int,
        algorithm: str = "EDF",
        aperiodic_queue: Optional[List[TaskControlBlock]] = None
    ) -> None:
        if aperiodic_queue is None:
            aperiodic_queue = []

        # tudo pra maiúsculo pra ficar de acordo com o dicionário
        algo_str = algorithm.upper()
        # extrai a substring RM ou EDF e seta como chave do dic
        if "RM" in algo_str:
            algo_key = "RM"
        elif "EDF" in algo_str:
            algo_key = "EDF"
        else:
            algo_key = "EDF"  # se não tiver a substring usa o edf como padrão

        # busca o algoritmo cadastrado
        priority_func = SCHEDULER_REGISTRY.get(algo_key, get_edf_priority_key)
        tcb_map = {t.id: t for t in tcbs}

        # IDs de tarefas atualmente vinculadas a algum servidor
        served_ids = {
            t.tarefa_atendida_id for t in tcbs
            if t.is_server and t.tarefa_atendida_id is not None
        }

        # 1 a   tualiza liberações de tarefas periódicas, aperiódicas e esporádicas
        for tcb in tcbs:
            # ignora servidores nesta etapa (tratados logo abaixo)
            if tcb.is_server:
                continue

            # ignora tarefas concluidas/suspensas/canceladas ou que atingiram o limite de execuções
            atingiu_limite = (
                tcb.limite_execucoes is not None
                and tcb.limite_execucoes > 0
                and tcb.execucoes_concluidas >= tcb.limite_execucoes
            )
            if tcb.estado in ["CONCLUIDA", "SUSPENSA", "CANCELADA"] or atingiu_limite:
                continue

            # tarefas esporádicas: libera todos os eventos com instante <= current_tick
            if tcb.tipo_entidade == "ESPORADICA":
                while (
                    tcb.proximo_evento_idx < len(tcb.eventos_absolutos)
                    and tcb.eventos_absolutos[tcb.proximo_evento_idx] <= current_tick
                ):
                    release_tick = tcb.eventos_absolutos[tcb.proximo_evento_idx]
                    prazo_abs = release_tick + tcb.prazo_relativo
                    tcb.instancias_pendentes.append({
                        "release": release_tick,
                        "prazo_absoluto": prazo_abs
                    })
                    aperiodic_queue.append(tcb)
                    tcb.proximo_evento_idx += 1

                    # Só atualiza estado/prazo ativo se não estiver sendo executada neste momento
                    if tcb.estado != "EXECUTANDO" and tcb.id not in served_ids:
                        tcb.estado = "PRONTA"
                        tcb.prazo_absoluto = tcb.instancias_pendentes[0]["prazo_absoluto"]

                # Atualiza o próximo release futuro (se houver)
                if tcb.proximo_evento_idx < len(tcb.eventos_absolutos):
                    tcb.proximo_release = tcb.eventos_absolutos[tcb.proximo_evento_idx]
                else:
                    tcb.proximo_release = None
                continue

            # tarefas aperiódicas entram uma única vez na aperiodic_queue
            if tcb.tipo_entidade == "APERIODICA":
                if tcb.proximo_release is not None and tcb.proximo_release <= current_tick:
                    if tcb not in aperiodic_queue and tcb.estado != "EXECUTANDO" and tcb.id not in served_ids:
                        tcb.estado = "PRONTA"
                        aperiodic_queue.append(tcb)
                continue

            # tarefas periódicas: vê se o relógio atingiu o tempo de liberação e coloca na fila de prontas
            if tcb.proximo_release is not None and tcb.proximo_release <= current_tick:
                if tcb not in ready_queue and tcb.estado != "EXECUTANDO":
                    tcb.estado = "PRONTA"
                    ready_queue.append(tcb)

        # 2 atualiza recargas e elegibilidade dos servidores
        for tcb in tcbs:
            if not tcb.is_server:
                continue
            if tcb.estado in ["CONCLUIDA", "SUSPENSA", "CANCELADA"] or current_tick < tcb.ingresso:
                continue

            RealTimeScheduler._processar_recargas_servidor(tcb, current_tick)

            # Verifica se há tarefa na fila, no próprio servidor ou em servidor menos prioritário
            tcb_key = priority_func(tcb, tcb.estado == "EXECUTANDO")
            tem_trabalho_preemptavel = any(
                other.is_server
                and other.id != tcb.id
                and other.tarefa_atendida_id is not None
                and tcb_key < priority_func(other, other.estado == "EXECUTANDO")
                for other in tcbs
            )

            tem_trabalho = (
                bool(aperiodic_queue)
                or (tcb.tarefa_atendida_id is not None)
                or tem_trabalho_preemptavel
            )
            tem_capacidade = (tcb.tipo_servidor == "BS") or (tcb.capacidade_restante > 0)

            # Regra do Polling Server (PS): sem trabalho na fila, perde a capacidade restante imediatamente
            if tcb.tipo_servidor == "PS" and not tem_trabalho and tcb.capacidade_restante > 0:
                tcb.capacidade_restante = 0
                tcb.duracao_restante = 0
                tem_capacidade = False

            # Se o servidor está sem trabalho ou sem capacidade, remove da CPU e da ready_queue
            if not tem_trabalho or not tem_capacidade:
                for cpu in cpus:
                    if cpu.status == CPU.STATUS_EXECUTANDO and cpu.current_task_id == tcb.id:
                        cpu.release_task(tcb)
                        RealTimeScheduler._devolver_tarefa_servidor(tcb, tcb_map, aperiodic_queue)
                if tcb in ready_queue:
                    ready_queue.remove(tcb)
                tcb.estado = "AGUARDANDO"
                continue

            # Servidor elegível: entra na ready_queue se ainda não estiver nela nem executando
            if tcb not in ready_queue and tcb.estado != "EXECUTANDO":
                tcb.estado = "PRONTA"
                ready_queue.append(tcb)

        # 3. Ordena a fila de prontos com base na função do algoritmo escolhido
        ready_queue.sort(key=lambda t: priority_func(t, False))

        # 4. Aloca tarefas da fila nas CPUs que estiverem desligadas
        for cpu in cpus:
            if cpu.status == CPU.STATUS_DESLIGADA and ready_queue:
                next_task = ready_queue.pop(0)
                cpu.assign_task(next_task)

        # 5. Avalia preempção nas CPUs que estão rodando tarefas
        while ready_queue:
            top_ready_task = ready_queue[0]  # pega o elemento de maior prioridade
            top_ready_key = priority_func(top_ready_task, False)  # calcula a prioridade da tarefa

            # variáveis pra armazenar a cpu com a tarefa de menor prioridade do sistema
            worst_cpu = None
            worst_running_key = None

            # localiza a CPU rodando a tarefa com a menor prioridade, ou seja, a maior chave
            for cpu in cpus:
                if cpu.status == CPU.STATUS_EXECUTANDO and cpu.current_task_id in tcb_map:
                    running_task = tcb_map[cpu.current_task_id]
                    running_key = priority_func(running_task, True)

                    if worst_running_key is None or running_key > worst_running_key:
                        worst_running_key = running_key
                        worst_cpu = cpu

            # se a tarefa do topo da fila for mais prioritária que a pior na CPU realiza preempção trocando a que está executando
            if worst_cpu and worst_running_key and top_ready_key < worst_running_key:
                # salva o id da task em uma variável
                preempted_task = tcb_map[worst_cpu.current_task_id]

                # se a tarefa preemptada for um servidor, devolve a tarefa atendida para a fila aperiódica
                if preempted_task.is_server:
                    RealTimeScheduler._devolver_tarefa_servidor(preempted_task, tcb_map, aperiodic_queue)

                # libera da cpu, muda o estado e inclui na fila de prontas
                worst_cpu.release_task(preempted_task)
                preempted_task.estado = "PRONTA"
                ready_queue.append(preempted_task)

                ready_queue.sort(key=lambda t: priority_func(t, False))  # reordena a fila após adicionar a tarefa preemptada

                # coloca a tarefa do topo da fila em execução na cpu
                new_task = ready_queue.pop(0)
                worst_cpu.assign_task(new_task)
            else:
                break

        # 6. Vincula tarefas da aperiodic_queue aos servidores que estão executando nas CPUs
        active_served_ids = {
            t.tarefa_atendida_id for t in tcbs
            if t.is_server and t.tarefa_atendida_id is not None
        }

        for cpu in cpus:
            if cpu.status == CPU.STATUS_EXECUTANDO and cpu.current_task_id in tcb_map:
                running_task = tcb_map[cpu.current_task_id]
                if running_task.is_server and running_task.tarefa_atendida_id is None:
                    # Seleciona a primeira tarefa da fila que não esteja sendo atendida por outro servidor
                    eligible_idx = next(
                        (i for i, t in enumerate(aperiodic_queue) if t.id not in active_served_ids),
                        None
                    )
                    if eligible_idx is not None:
                        ap_task = aperiodic_queue.pop(eligible_idx)
                        running_task.tarefa_atendida_id = ap_task.id
                        active_served_ids.add(ap_task.id)
                        ap_task.estado = "EXECUTANDO"
                        ap_task.cpu_alocada = running_task.cpu_alocada
                        if ap_task.tipo_entidade == "ESPORADICA" and ap_task.instancias_pendentes:
                            ap_task.prazo_absoluto = ap_task.instancias_pendentes[0]["prazo_absoluto"]
                    else:
                        # Caso haja mais servidores alocados do que tarefas elegíveis na fila, libera o excedente
                        cpu.release_task(running_task)
                        if running_task.tipo_servidor == "PS":
                            running_task.capacidade_restante = 0
                            running_task.duracao_restante = 0
                        running_task.estado = "AGUARDANDO"
                        next_periodic = next((t for t in ready_queue if not t.is_server), None)
                        if next_periodic:
                            ready_queue.remove(next_periodic)
                            cpu.assign_task(next_periodic)


# funciona como um ponto de entrada pro resto do código, repassando os argumentos recebidos pro método RealTimeScheduler.run()
def run_scheduler(
    tcbs: List[TaskControlBlock],  # lista de tcbs
    cpus: List[CPU],  # lista de cpus
    ready_queue: List[TaskControlBlock],  # lista de prontas
    current_tick: int,  # tick atual
    algorithm: str = "EDF",  # algoritmo
    aperiodic_queue: Optional[List[TaskControlBlock]] = None  # fila de aperiódicas/esporádicas
) -> None:
    RealTimeScheduler.run(tcbs, cpus, ready_queue, current_tick, algorithm, aperiodic_queue)  # chama a função atual repassando