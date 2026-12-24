"""CALL <call>: an operator-assisted call through this hamlet (first version).

A ham (the caller) asks the hamlet to reach someone (the target): `CALL W4C`. The hamlet answers right away with what
it knows, then:

- the target was heard on the caller's own mode recently  -> introduce: "call him direct";
- the target can be asked right now (connected to us, heard on APRS lately, or on a mode the guard lets us start a
  transmission on)                                         -> ask him "Y, N or SKED", pass the answer back;
- otherwise, or if he doesn't answer                       -> "Leave a message? Y/N", and the next line is stored.

The answer to the caller later on is a reply to the caller's own request (kind "reply"); asking the target is a new
transmission (kind "unprompted"), so on HF outside the automatic-control segments that only happens while the
operator is attending: the guard decides. v1 introduces the two hams; it doesn't relay their conversation.

The station supplies three hooks: locate(target, caller_channel) -> Where, probe(where, text, on_fail) -> bool,
notify(caller, channel, text) -> None.
"""
from __future__ import annotations

import collections
import time
from dataclasses import dataclass, field

CALLS_PER_HOUR = 3
DECLINED_S = 60 * 60          # after an N, don't ask that ham again for an hour
WAIT_S = {"aprs": 4 * 60, "session": 3 * 60, "js8": 6 * 60, "keyboard": 6 * 60}
OFFER_S = 10 * 60             # "Leave a message? Y/N" stays open this long
HOLD_S = 10 * 60              # a call that needs the operator waits this long for his Send / Don't
YES, NO = {"Y", "YES", "YEP", "OK"}, {"N", "NO", "NOPE"}


def ago(s: float) -> str:
    m = int(s // 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 90 else f"{round(m / 60)} h ago"


@dataclass
class Where:
    how: str                 # "session" | "aprs" | "js8" | "keyboard" | "here" | "far" | "none"
    label: str = ""          # "APRS 144.390", "JS8 7.078"
    seen: float | None = None
    can_ask: bool = False
    why: str = ""            # why we can't ask, for the log
    channel: str = ""
    dest: str = ""           # exact call heard (with SSID)
    needs_op: bool = False   # can't ask now, but could with the operator at the station: hold it for him


@dataclass
class Call:
    caller: str
    target: str
    channel: str             # where the caller asked (answers go back there)
    caller_label: str
    where: Where
    started: float
    deadline: float
    state: str = "asking"    # held (waiting for the operator) | asking | done
    events: list = field(default_factory=list)
    text: str = ""           # what we'll send the target


class CallDesk:
    def __init__(self, store, mycall: str, now=time.time, log=None):
        self.store, self.mycall, self.now = store, mycall.upper(), now
        self.log = log or (lambda *a, **k: None)
        self.locate = lambda target, channel: Where("none")
        self.probe = lambda where, text, on_fail=None: False
        self.notify = lambda caller, channel, text: None
        self.label_of = lambda channel: channel
        self.calls: dict[str, Call] = {}                  # by caller
        self.offers: dict[str, dict] = {}                 # caller -> {"target", "channel", "until", "typing"}
        self.declined: dict[str, float] = {}              # target -> when he said N
        self._recent: dict[str, collections.deque] = {}

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def base(call: str) -> str:
        return (call or "").split("-")[0].upper()

    def _by_target(self, target: str) -> Call | None:
        b = self.base(target)
        return next((c for c in self.calls.values() if self.base(c.target) == b and c.state == "asking"), None)

    def _busy(self, target: str) -> bool:
        b = self.base(target)
        return any(self.base(c.target) == b and c.state in ("asking", "held") for c in self.calls.values())

    def _offer(self, caller: str, target: str, channel: str, text: str) -> str:
        self.offers[caller] = {"target": target, "channel": channel, "until": self.now() + OFFER_S, "typing": False}
        return text + " Leave a message? Y/N"

    # ------------------------------------------------------------------ CALL <call>
    def request(self, caller: str, rest: str, channel: str) -> str:
        from .engine import is_call
        caller = caller.upper()
        target = (rest.split() or [""])[0].upper()
        if not target or not is_call(target):
            return "CALL <call>, e.g. CALL W4ABC"
        if self.base(target) == self.base(caller):
            return "That's you! CALL <call> to reach someone else."
        if self.base(target) == self.base(self.mycall):
            return "That's this hamlet. ? for the menu, CHAT to page the operator."
        if caller in self.calls and self.calls[caller].state in ("asking", "held"):
            return f"Still looking for {self.calls[caller].target}. Stand by."
        q = self._recent.setdefault(caller, collections.deque())
        while q and self.now() - q[0] > 3600:
            q.popleft()
        if len(q) >= CALLS_PER_HOUR:
            return f"That's {CALLS_PER_HOUR} calls this hour. MSG {target} <text> to leave a message."
        q.append(self.now())
        if self.now() - self.declined.get(self.base(target), -1e9) < DECLINED_S:
            return f"{target} can't talk right now. MSG {target} <text> to leave a message."
        if self._busy(target):
            return f"Someone is already calling {target}. MSG {target} <text> to leave a message."
        w = self.locate(target, channel)
        how = "held" if (not w.can_ask and w.needs_op) else w.how  # held = waiting for the operator's Send / Don't
        self.log(caller, target, f"CALL {target} from {caller}: {how} {w.label} {w.why}".strip())
        if w.how == "here":
            return f"{target} was heard on this mode {ago(self.now() - (w.seen or self.now()))}. Call him direct, or MSG {target} <text>."
        if w.how == "none":
            return self._offer(caller, target, channel, f"{target} not heard here.")
        heard = ago(self.now() - (w.seen or self.now()))
        if not w.can_ask and w.needs_op:  # only with the operator at the station: hold it for his Send / Don't
            c = Call(caller, target, channel, self.label_of(channel), w, self.now(), self.now() + HOLD_S, state="held")
            c.text = f"{caller} ({c.caller_label}) wants you via {self.mycall}. Y, N or SKED <when>?"
            self.calls[caller] = c
            return f"Looking for {target}: heard {heard} on {w.label}. Asking the operator to call him: stand by, up to {HOLD_S // 60} min."
        if not w.can_ask:
            return self._offer(caller, target, channel, f"{target} heard {heard} on {w.label}, "
                                                        "I can't call him from here now.")
        c = Call(caller, target, channel, self.label_of(channel), w, self.now(), self.now() + WAIT_S.get(w.how, 300))
        text = f"{caller} ({c.caller_label}) wants you via {self.mycall}. Y, N or SKED <when>?"
        if not self.probe(w, text, lambda: self._no_answer(c, "no ack")):
            return self._offer(caller, target, channel, f"{target} heard {ago(self.now() - (w.seen or self.now()))} on {w.label}, "
                                                        "but I couldn't send to him.")
        self.calls[caller] = c
        return f"Looking for {target}: heard {ago(self.now() - (w.seen or self.now()))} on {w.label}. Asking him, stand by."

    # ------------------------------------------------------------------ answers and the message offer
    def intercept(self, who: str, raw: str, channel: str) -> tuple[str, list] | None:
        """Called for every line before the normal commands. Returns (reply, events) when it's ours."""
        who = who.upper()
        up = raw.strip().upper()
        o = self.offers.get(who)
        if o and self.now() > o["until"]:
            self.offers.pop(who, None)
            o = None
        if o:
            if o["typing"]:
                self.offers.pop(who, None)
                if up in ("73", "N", "NO", "CANCEL"):
                    return "OK, nothing stored. 73", []
                self.store.add_message(who, o["target"], raw.strip(), channel)
                self.log(who, o["target"], f"message for {o['target']} from {who} (after CALL)")
                return f"Stored for {o['target']}. He's told when he's heard here.", [("mail", self.base(o["target"]))]
            if up in YES:
                o["typing"] = True
                o["until"] = self.now() + OFFER_S
                return f"Type your message for {o['target']} (one line).", []
            if up in NO:
                self.offers.pop(who, None)
                return "OK. 73", []
            self.offers.pop(who, None)      # anything else: carry on as normal
        c = self._by_target(who)
        if c and (up in YES or up in NO or up.startswith("SKED")):
            return self._answered(c, who, raw.strip(), up), []
        return None

    def _answered(self, c: Call, who: str, raw: str, up: str) -> str:
        c.state = "done"
        self.calls.pop(c.caller, None)
        if up in YES:
            self.notify(c.caller, c.channel, f"{c.target} says YES. He's on {c.where.label}: meet him there.")
            self.log(c.caller, c.target, f"{c.target} said yes to {c.caller}")
            return f"Thanks. {c.caller} is on {c.caller_label}. 73"
        if up in NO:
            self.declined[self.base(c.target)] = self.now()
            self.notify(c.caller, c.channel, f"{c.target} can't talk now. MSG {c.target} <text> to leave a message.")
            self.log(c.caller, c.target, f"{c.target} said no to {c.caller}")
            return "OK, I'll tell him. 73"
        sked = raw[4:].strip(" :") or "later"
        self.notify(c.caller, c.channel, f"{c.target} says SKED {sked}")
        self.log(c.caller, c.target, f"{c.target} to {c.caller}: SKED {sked}")
        return f"Passed to {c.caller}. 73"

    def _no_answer(self, c: Call, why: str) -> None:
        if c.state != "asking":
            return
        c.state = "done"
        self.calls.pop(c.caller, None)
        self.log(c.caller, c.target, f"no answer from {c.target} for {c.caller} ({why})")
        self.notify(c.caller, c.channel, self._offer(c.caller, c.target, c.channel,
                                                     f"No answer from {c.target} ({c.where.label})."))

    # ------------------------------------------------------------------ the operator's Send / Don't
    def needs(self) -> list[dict]:
        return [{"caller": c.caller, "target": c.target, "via": c.where.label, "air": c.text, "why": c.where.why,
                 "since": c.started, "expires": c.deadline, "caller_via": c.caller_label}
                for c in self.calls.values() if c.state == "held"]

    def approve(self, caller: str) -> tuple[bool, str]:
        c = self.calls.get(caller.upper())
        if not c or c.state != "held" or self.now() > c.deadline:
            return False, "nothing waiting for that caller (answered or expired)"
        c.state, c.deadline = "asking", self.now() + WAIT_S.get(c.where.how, 300)
        self.log(c.caller, c.target, f"the operator sent {c.caller}'s call to {c.target} ({c.where.label})")
        if not self.probe(c.where, c.text, lambda: self._no_answer(c, "no ack")):
            c.state = "done"
            self.calls.pop(c.caller, None)
            self.notify(c.caller, c.channel, self._offer(c.caller, c.target, c.channel, f"Couldn't send to {c.target}."))
            return False, "the guard or the program refused it"
        return True, f"asking {c.target} on {c.where.label}"

    def decline(self, caller: str) -> tuple[bool, str]:
        c = self.calls.get(caller.upper())
        if not c or c.state != "held":
            return False, "nothing waiting for that caller"
        self._give_up(c, f"The operator can't call {c.target} now.", "the operator said don't")
        return True, f"{c.caller} is offered to leave a message"

    def _give_up(self, c: Call, text: str, why: str) -> None:
        c.state = "done"
        self.calls.pop(c.caller, None)
        self.log(c.caller, c.target, f"{c.caller} calling {c.target}: not sent ({why})")
        self.notify(c.caller, c.channel, self._offer(c.caller, c.target, c.channel, text))

    def tick(self) -> None:
        t = self.now()
        for c in list(self.calls.values()):
            if c.state == "held" and t > c.deadline:
                self._give_up(c, f"Couldn't reach {c.target}: the operator isn't at the station.", "no answer from the operator")
        for c in list(self.calls.values()):
            if c.state == "asking" and t > c.deadline:
                self._no_answer(c, "timed out")
        for k, o in list(self.offers.items()):
            if t > o["until"]:
                self.offers.pop(k, None)

    def view(self) -> list[dict]:
        return [{"caller": c.caller, "target": c.target, "via": c.where.label, "since": c.started}
                for c in self.calls.values() if c.state == "asking"]
