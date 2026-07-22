from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional, Callable
import pandas as pd

from .types import Bar, Order, Fill, Position, Portfolio, BacktestResult

class DataSource(ABC):
    '''
    Abstract base class for data sources
    Change data source without changing the backtest logic
    '''
    @abstractmethod
    def get_bars(
        self,
        symbol: str,
        start_time: datetime,
        end_time: datetime,
        interval: str = "1d",
    ) -> pd.DataFrame:
        '''
        Get bars for a given symbol, start time, end time, and interval
        '''
        pass

class Strategy(ABC):
    '''
    Abstract base class for strategies
    Implement the logic of the strategy
    '''
    @abstractmethod
    def init(self, portfolio: Portfolio):
        '''
        Initialize the strategy
        Get Portfolio information
        '''
        pass

    @abstractmethod
    def on_bar(
        self,
        bar: Bar,
        portfolio: Portfolio
    ) -> List[Order]:
        '''
        On new bar data, decide whether to enter or exit a position
        '''
        pass

    @abstractmethod
    def on_start(self):
        pass

    @abstractmethod
    def on_end(self, portfolio: Portfolio):
        pass

class Broker(ABC):
    '''
    Abstract base class for brokers
    Simulate order execution and account management
    '''

    @abstractmethod
    def submit_order(self, order: Order) -> Optional[Fill]:
        '''
        Submit an order and return the fill (if not filled, return None)
        '''
        pass

    @abstractmethod
    def submit_order_with_price(
        self,
        order: Order,
        fill_price: float,
        timestamp: datetime,
    ) -> Optional[Fill]:
        '''
        Submit an order at a specific price and timestamp (for backtest simulation)
        '''
        pass

    @abstractmethod
    def get_portfolio(self) -> Portfolio:
        '''
        Get the current portfolio snapshot
        '''
        pass

    @abstractmethod
    def update_market_price(self, symbol: str, price: float, timestamp: datetime):
        '''
        Update the market price for a given symbol
        Used for calculating the position market value
        '''
        pass

    @abstractmethod
    def get_portfolio_at_time(self, timestamp: datetime) -> Portfolio:
        '''
        Get the portfolio snapshot at a specific backtest timestamp
        '''
        pass

CommissionFunc = Callable[[Order, float], float]
