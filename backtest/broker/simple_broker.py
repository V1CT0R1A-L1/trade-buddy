from datetime import datetime
from typing import Dict, Optional, Callable
import copy

from ..core.types import Order, Fill, Position, Portfolio, OrderSide
from ..core.interfaces import Broker, CommissionFunc

class SimpleBroker(Broker):
    '''
    Simple broker that simulates order execution and account management
    Mocks:
    - Market order: filled at next bar open
    - Supports configurable commission fee
    - does not support limit price orders
    '''
    def __init__(
        self,
        initial_cash: float,
        commission_func: Optional[CommissionFunc] = None,
    ):
        self.cash = initial_cash
        self.initial_cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.current_prices: Dict[str, float] = {}
        self.trades: list[Fill] = []
        self._last_timestamp: Optional[datetime] = None

        if commission_func is None:
            self.commission_func = self._default_commission
        else:
            self.commission_func = commission_func

    def _default_commission(self, order: Order, price: float) -> float:
        '''
        Default commission function uses Fidelity's Model
        Sell: 0.001%
        Buy: 0
        '''
        if order.is_sell:
            return order.quantity * price * 0.00001
        return 0.0

    def submit_order_with_price(
        self,
        order: Order,
        fill_price: float,
        timestamp: datetime
    ) -> Optional[Fill]:
        commission = self.commission_func(order, fill_price)
        order_value = order.quantity * fill_price
        if order.is_buy:
            total_cost = order_value + commission
            if self.cash < total_cost:
                return None
            self.cash -= total_cost
            if order.symbol in self.positions:
                pos = self.positions[order.symbol]
                total_quantity = pos.quantity + order.quantity
                total_cost_basis = pos.average_cost * pos.quantity + order_value
                new_avg_cost = total_cost_basis / total_quantity
                self.positions[order.symbol] = Position(
                    symbol=order.symbol,
                    quantity=total_quantity,
                    average_cost=new_avg_cost
                )
            else:
                self.positions[order.symbol] = Position(
                    symbol=order.symbol,
                    quantity=order.quantity,
                    average_cost=fill_price
                )
        else:
            pos = self.positions.get(order.symbol)
            if not pos or pos.quantity < order.quantity:
                return None
            self.cash += order_value - commission
            remaining_quantity = pos.quantity - order.quantity
            if remaining_quantity == 0:
                del self.positions[order.symbol]
            else:
                self.positions[order.symbol] = Position(
                    symbol=order.symbol,
                    quantity=remaining_quantity,
                    average_cost=pos.average_cost
                )
        fill = Fill(
                order=order,
                price=fill_price,
                quantity=order.quantity,
                commission=commission,
                timestamp=timestamp
            )
        self.trades.append(fill)
        return fill

    def get_portfolio(self) -> Portfolio:
        '''
        Get the current portfolio snapshot
        '''
        total_value = self.cash
        for symbol, pos in self.positions.items():
            if symbol in self.current_prices:
                total_value += pos.market_value(self.current_prices[symbol])

        timestamp = self._last_timestamp or datetime.now()
        return Portfolio(
            cash=self.cash,
            positions=copy.deepcopy(self.positions),
            total_value=total_value,
            timestamp=timestamp
        )

    def update_market_price(self, symbol: str, price: float, timestamp: datetime):
        self.current_prices[symbol] = price
        self._last_timestamp = timestamp

    def get_portfolio_at_time(self, timestamp: datetime) -> Portfolio:
        '''
        Get the portfolio snapshot at a specific time
        '''
        total_value = self.cash
        for symbol, pos in self.positions.items():
            if symbol in self.current_prices:
                total_value += pos.market_value(self.current_prices[symbol])

        return Portfolio(
            cash=self.cash,
            positions=copy.deepcopy(self.positions),
            total_value=total_value,
            timestamp=timestamp
        )

    def submit_order(self, order: Order) -> Optional[Fill]:
        '''
        Submit an order and return the fill (if not filled, return None)
        '''
        if order.symbol not in self.current_prices:
            return None
        timestamp = self._last_timestamp or datetime.now()
        return self.submit_order_with_price(
            order, self.current_prices[order.symbol], timestamp
        )