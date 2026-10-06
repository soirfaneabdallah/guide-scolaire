# ia-service/src/services/exercise/agents/base_agent.py

import logging
from abc import ABC, abstractmethod
from ..schemas import AgentState

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Classe de base pour tous les agents."""

    name: str = "BaseAgent"

    def __init__(self):
        self.logger = logging.getLogger(f"agent.{self.name}")

    @abstractmethod
    async def run(self, state: AgentState) -> AgentState:
        """
        Exécute l'agent et met à jour l'état.
        Chaque agent DOIT retourner l'état modifié.
        """
        ...

    def log(self, message: str, level: str = "info"):
        getattr(self.logger, level)(f"[{self.name}] {message}")