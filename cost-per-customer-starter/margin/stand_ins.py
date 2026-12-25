"""A stand-in for the parts of Stripe that this code reads and writes. Same shapes as the documented API, no network."""
from types import SimpleNamespace as Obj


class FakeStripe:
    def __init__(self):
        self.moves, self.paid, self.meter, self.fail_meter = [], [], {}, 0
        self.v1 = Obj(
            balance_transactions=Obj(list=self._moves),
            invoice_payments=Obj(list=self._paid),
            billing=Obj(meter_events=Obj(create=self._meter)),
        )

    # --- what happened in the made-up shop
    def pay(self, customer, cents, at, period=None, fee=None, currency="usd"):
        fee = round(cents * 0.029) + 30 if fee is None else fee
        n = len(self.moves) + 1
        charge = Obj(object="charge", id=f"ch_{n}", customer=customer, payment_intent=f"pi_{n}", created=at)
        self.moves.append(Obj(id=f"txn_{n}", type="charge", net=cents - fee, currency=currency, created=at, source=charge))
        if period:
            invoice = Obj(lines=Obj(data=[Obj(period=Obj(start=period[0], end=period[1]))]))
            self.paid.append(Obj(created=at, payment=Obj(type="payment_intent", payment_intent=charge.payment_intent), invoice=invoice))
        return charge

    def give_back(self, charge, cents, at, kind="refund", fee=0):
        move = {"refund": "refund", "dispute": "adjustment"}[kind]
        self.moves.append(Obj(id=f"txn_{len(self.moves) + 1}", type=move, net=-cents - fee, currency="usd", created=at, source=Obj(object=kind, charge=charge)))

    def fee(self, cents, at, kind="stripe_fee"):
        self.moves.append(Obj(id=f"txn_{len(self.moves) + 1}", type=kind, net=-cents, currency="usd", created=at, source=None))

    # --- what Stripe answers
    def _list(self, rows, params):
        window = params["created"]
        rows = [r for r in rows if window["gte"] <= r.created < window["lt"]]
        return Obj(auto_paging_iter=lambda: iter(rows))

    def _moves(self, params):
        assert "data.source.charge" in params["expand"]
        return self._list(self.moves, params)

    def _paid(self, params):
        assert "data.invoice" in params["expand"]
        return self._list(self.paid, params)

    def _meter(self, params):
        if self.fail_meter:
            self.fail_meter -= 1
            raise ConnectionError("the line dropped")
        self.meter.setdefault(params["identifier"], params)  # the same identifier again within a day: Stripe keeps one
