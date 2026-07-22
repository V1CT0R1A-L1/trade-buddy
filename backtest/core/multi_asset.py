from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List

from .types import Bar, Order, Portfolio


class MultiAssetStrategy(ABC):
    """Strategy that trades multiple symbols on a shared calendar."""

    @abstractmethod
    def init(self, portfolio: Portfolio):
        pass

    @abstractmethod
    def on_start(self):
        pass

    @abstractmethod
    def on_end(self, portfolio: Portfolio):
        pass

    @abstractmethod
    def on_bars(self, bars: Dict[str, Bar], portfolio: Portfolio) -> List[Order]:
        """Receive one bar per symbol (same timestamp). Return orders for any symbol."""
        pass
