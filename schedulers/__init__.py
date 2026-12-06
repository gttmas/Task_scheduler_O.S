"""
pacote de algoritmos de escalonamento de tempo real

módulo de exportação de interfaces do pacote
"""

from .schedulers import run_scheduler, RealTimeScheduler, SCHEDULER_REGISTRY
from .schedulers import get_rm_priority_key
from .schedulers import get_edf_priority_key

__all__ = [
    "run_scheduler",
    "RealTimeScheduler",
    "SCHEDULER_REGISTRY",
    "get_rm_priority_key",
    "get_edf_priority_key",
]