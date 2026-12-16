"""Local planning for trusted node observations; no transport or execution."""
from dataclasses import dataclass
from threading import Lock
import re
import time
import uuid

MIB = 1024**2
BACKENDS = frozenset(('cpu', 'cuda', 'rocm', 'mps'))


class NodeUnavailable(RuntimeError):
    pass


def _id(value):
    return isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', value) is not None


def _int(value, low, high):
    return type(value) is int and low <= value <= high


@dataclass(frozen=True)
class Node:
    backends: frozenset
    slots: int
    ram: int
    seen: float


@dataclass(frozen=True)
class Lease:
    token: str
    node: str
    backend: str
    ram: int
    deadline: float


class NodeRegistry:
    """Bounded, in-memory, single-coordinator reservations for trusted callers."""
    def __init__(self, allowed, *, clock=time.monotonic):
        if not isinstance(allowed, (list, tuple)) or not 1 <= len(allowed) <= 64 or any(not _id(n) for n in allowed) or len(set(allowed)) != len(allowed):
            raise ValueError('Invalid node allowlist')
        self.allowed = frozenset(allowed)
        self.clock = clock
        self.lock = Lock()
        self.nodes = {}
        self.leases = {}

    def observe(self, node, backends, slots, ram):
        if not _id(node) or node not in self.allowed:
            raise NodeUnavailable('Node not permitted')
        if (not isinstance(backends, (list, tuple)) or not 1 <= len(backends) <= len(BACKENDS)
                or any(not isinstance(b, str) or b not in BACKENDS for b in backends)
                or len(set(backends)) != len(backends) or not _int(slots, 0, 4)
                or not _int(ram, 0, 2**50)):
            raise ValueError('Invalid node capacity')
        with self.lock:
            self.nodes[node] = Node(frozenset(backends), slots, ram, self.clock())

    def reserve(self, backend, ram, *, authorized=False, seconds=30, target_node=None):
        if authorized is not True:
            raise NodeUnavailable('Explicit planning authorization required')
        if not isinstance(backend, str) or backend not in BACKENDS or not _int(ram, MIB, 2**50) or not _int(seconds, 1, 120):
            raise ValueError('Invalid reservation')
        if target_node is not None and (not _id(target_node) or target_node not in self.allowed):
            raise NodeUnavailable('Target node not permitted')
        with self.lock:
            now = self.clock()
            if len(self.leases) >= 128:
                raise NodeUnavailable('Reservation limit reached')
            candidates = []
            for name, node in self.nodes.items():
                if target_node is not None and name != target_node:
                    continue
                active = [x for x in self.leases.values() if x.node == name]
                if not 0 <= now-node.seen <= 15 or any(now >= x.deadline for x in active):
                    continue
                free = node.ram-sum(x.ram for x in active)
                if backend in node.backends and len(active) < node.slots and ram <= free:
                    candidates.append((len(active), -free, name))
            if not candidates:
                raise NodeUnavailable('No eligible local plan')
            name = min(candidates)[2]
            lease = Lease(uuid.uuid4().hex, name, backend, ram, now+seconds)
            self.leases[lease.token] = lease
            return lease

    def release(self, token, *, stopped=False):
        # Expiry is not evidence that a worker has stopped.
        if stopped is not True or not isinstance(token, str):
            raise NodeUnavailable('Trusted stop confirmation required')
        with self.lock:
            if token not in self.leases:
                raise NodeUnavailable('Unknown reservation')
            del self.leases[token]

    def status(self):
        with self.lock:
            now = self.clock()
            return {'observed_nodes': len(self.nodes), 'reservations': len(self.leases),
                    'expired_unconfirmed': sum(now >= x.deadline for x in self.leases.values()),
                    'stale_nodes': sum(not 0 <= now-n.seen <= 15 for n in self.nodes.values()),
                    'scope': 'in_memory_planning_only', 'remote_execution_authorized': False,
                    'automatic_spend': False, 'hardware_qualified': False}
