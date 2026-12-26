"""A fake fldigi: the XML-RPC methods HAMLET uses, on a free local port. For tests and the simulator."""
from __future__ import annotations

import threading
import time
import xmlrpc.client
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

NAMES = ["CW", "BPSK31", "BPSK63", "OLIVIA-8/250", "OLIVIA-16/500", "RTTY", "MFSK16", "THOR16", "NULL"]


class _Quiet(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/", "/RPC2")

    def log_message(self, *a):  # keep test output clean
        pass


class FakeFldigi:
    def __init__(self, names=None, chars_per_s: float = 200.0):
        self.names = list(names or NAMES)
        self.cps = chars_per_s
        self.modem, self.carrier, self.rsid, self.txid, self.squelch = "BPSK31", 1000, True, True, False
        self.afc = False
        self.rx_queue = ""
        self.window = ""  # fldigi's receive window (all text so far), for text.get_rx
        self.tx_buffer = ""
        self.sent: list[str] = []  # each completed transmission's text
        self.state = "RX"
        self.calls: list[str] = []
        self.stuck = False  # simulate a transmission that never ends
        self._lock = threading.Lock()
        self._srv = SimpleXMLRPCServer(("127.0.0.1", 0), requestHandler=_Quiet, allow_none=True, logRequests=False)
        self.port = self._srv.server_address[1]
        reg = self._srv.register_function
        reg(lambda: self.names, "modem.get_names")
        reg(self._set_modem, "modem.set_by_name")
        reg(lambda: self.modem, "modem.get_name")
        reg(lambda: self.carrier, "modem.get_carrier")
        reg(self._setter("carrier"), "modem.set_carrier")
        reg(self._setter("rsid"), "main.set_rsid")
        reg(self._setter("txid"), "main.set_txid")
        reg(self._setter("squelch"), "main.set_squelch")
        reg(self._setter("afc"), "main.set_afc")
        reg(self._rx, "rx.get_data")
        reg(lambda: len(self.window), "text.get_rx_length")
        reg(lambda start, n: xmlrpc.client.Binary(self.window[start:start + n].encode()), "text.get_rx")
        reg(self._clear_tx, "text.clear_tx")
        reg(self._add_tx, "text.add_tx")
        reg(self._tx, "main.tx")
        reg(lambda: self.state, "main.get_trx_state")
        reg(self._abort, "main.abort")
        reg(lambda: "4.2.10", "fldigi.version")
        self._thread = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> None:
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()

    # --- what a caller "sends" (appears in fldigi's received text)
    def hear(self, text: str) -> None:
        with self._lock:
            self.rx_queue += text
            self.window += text

    # --- XML-RPC methods
    def _setter(self, attr):
        def f(v):
            self.calls.append(attr)
            old = getattr(self, attr)
            setattr(self, attr, v)
            return old
        return f

    def _set_modem(self, name):
        if name not in self.names:
            raise ValueError(f"no modem {name}")
        self.modem = name
        return name

    def _rx(self):
        with self._lock:
            data, self.rx_queue = self.rx_queue, ""
        return xmlrpc.client.Binary(data.encode())

    def _clear_tx(self):
        self.tx_buffer = ""
        return None

    def _add_tx(self, text):
        self.tx_buffer += text
        return None

    def _tx(self):
        self.state = "TX"
        text = self.tx_buffer
        if self.stuck:
            return None

        def finish():
            time.sleep(min(3.0, len(text) / self.cps))
            if self.state == "TX":
                self.sent.append(text.replace("^r", "").strip())
                self.hear(text.replace("^r", ""))  # fldigi shows our own transmission in its RX text
                self.state = "RX"
        threading.Thread(target=finish, daemon=True).start()
        return None

    def _abort(self):
        self.state = "RX"
        return None
