"""
Data Types Used for Backtesting
Includes:
- Order Types
- Bar Data
- Order and Fill Data
- Position and Portfolio Data
- Backtest Result Data
"""

from datetime import datetime
from statistics import mean, pstdev
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, Field

class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"

class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"

class Bar(BaseModel): # K线数据
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int

    class Config:
        frozen = True

class Order(BaseModel):
    symbol: str
    side: OrderSide
    quantity: int
    order_type: OrderType = OrderType.MARKET
    limit_price: Optional[float] = None
    timestamp: datetime

    @property
    def is_buy(self) -> bool:
        return self.side == OrderSide.BUY

    @property
    def is_sell(self) -> bool:
        return self.side == OrderSide.SELL

    @property
    def is_market(self) -> bool:
        return self.order_type == OrderType.MARKET

    @property
    def is_limit(self) -> bool:
        return self.order_type == OrderType.LIMIT

class Fill(BaseModel): # 成交记录
    order: Order
    price: float
    quantity: int # actual filled quantity
    commission: float
    timestamp: datetime

    @property
    def value(self) -> float:
        return self.price * self.quantity

    @property
    def net_amount(self) -> float:
        '''Net cost (positive if cost is paid, negative if earning is received)'''
        if self.order.is_buy:
            return -(self.value + self.commission)
        else:
            return self.value - self.commission

class Position(BaseModel): # 持仓信息
    symbol: str
    quantity: int
    average_cost: float

    def market_value(self, current_price: float) -> float:
        return self.quantity * current_price

    def unrealized_pnl(self, current_price: float) -> float:
        return self.quantity * (current_price - self.average_cost)

class Portfolio(BaseModel): # 投资组合
    cash: float
    positions: dict[str, Position]  # symbol -> Position
    total_value: float
    timestamp: datetime

    def get_position(self, symbol: str) -> Optional[Position]:
        return self.positions.get(symbol)

class BacktestResult(BaseModel):
    initial_cash: float
    final_cash: float
    final_value: float
    total_return: float
    annualized_return: Optional[float] = None
    max_drawdown: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    trades: List[Fill] = Field(default_factory=list)
    equity_curve: List[tuple[datetime, float]] = Field(default_factory=list)

    def calculate_metrics(self, trading_days_per_year: int = 252):
        """Populate annualized return, max drawdown, and Sharpe from equity curve."""
        if not self.equity_curve or self.initial_cash <= 0:
            return

        values = [v for _, v in self.equity_curve]
        n = len(values)
        if n >= 2:
            years = n / trading_days_per_year
            if years > 0 and self.final_value > 0:
                self.annualized_return = (self.final_value / self.initial_cash) ** (1 / years) - 1

            daily_returns = [
                (values[i] - values[i - 1]) / values[i - 1]
                for i in range(1, n)
                if values[i - 1] > 0
            ]
            if daily_returns:
                mean_return = mean(daily_returns)
                std_return = pstdev(daily_returns)
                if std_return > 0:
                    self.sharpe_ratio = (mean_return / std_return) * (trading_days_per_year ** 0.5)

        peak = values[0]
        max_dd = 0.0
        for value in values:
            if value > peak:
                peak = value
            if peak > 0:
                drawdown = (peak - value) / peak
                if drawdown > max_dd:
                    max_dd = drawdown
        self.max_drawdown = max_dd
