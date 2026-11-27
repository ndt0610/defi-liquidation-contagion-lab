"""Backward induction with certified bimatrix Nash play at every public history.

The complete strategy is finite and history-indexed. Chance nodes are supplied as
explicit finite outcome distributions, so numerical certification evaluates expected
payoffs rather than one sampled random seed.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations
from typing import Callable, Generic, Hashable, TypeVar

import numpy as np
from scipy.optimize import linprog

S = TypeVar("S")
A = TypeVar("A")


@dataclass(frozen=True)
class Outcome(Generic[S]):
    probability: float
    next_state: S
    payoff: tuple[float, float]


@dataclass
class NodeCertificate:
    history: tuple[int, ...]
    strategy_0: tuple[float, ...]
    strategy_1: tuple[float, ...]
    expected_payoff: tuple[float, float]
    regret_0: float
    regret_1: float
    degenerate: bool
    enumerated_equilibria_count: int
    status: str = "solved"


@dataclass
class SolveResult:
    status: str
    value: tuple[float, float] | None
    root: NodeCertificate | None
    certificates: list[NodeCertificate]
    reason: str = ""


@dataclass(frozen=True)
class FiniteGame(Generic[S, A]):
    actions: Callable[[S, int, int], tuple[A, ...]]
    transition: Callable[[S, A, A, int], tuple[Outcome[S], ...]]
    state_key: Callable[[S], Hashable] | None = None


class _Unsolved(Exception):
    pass


def _strict_feasible_mixture(payoff: np.ndarray, support_self: tuple[int, ...], support_opponent: tuple[int, ...]) -> np.ndarray | None:
    """Find an opponent mixture that makes exactly the given self support best responding."""
    chosen = list(support_opponent)
    n = len(chosen)
    # Variables: opponent probabilities, common best-response payoff, minimum support mass.
    objective = np.zeros(n + 2)
    objective[-1] = -1.0
    eq_rows: list[np.ndarray] = []
    eq_rhs: list[float] = []
    sum_row = np.zeros(n + 2)
    sum_row[:n] = 1
    eq_rows.append(sum_row)
    eq_rhs.append(1.0)
    for i in support_self:
        row = np.zeros(n + 2)
        row[:n] = payoff[i, chosen]
        row[n] = -1
        eq_rows.append(row)
        eq_rhs.append(0.0)
    ub_rows: list[np.ndarray] = []
    for i in range(payoff.shape[0]):
        if i not in support_self:
            row = np.zeros(n + 2)
            row[:n] = payoff[i, chosen]
            row[n] = -1
            ub_rows.append(row)
    for j in range(n):
        row = np.zeros(n + 2)
        row[j] = -1
        row[-1] = 1
        ub_rows.append(row)
    result = linprog(
        objective,
        A_ub=np.array(ub_rows) if ub_rows else None,
        b_ub=np.zeros(len(ub_rows)) if ub_rows else None,
        A_eq=np.array(eq_rows), b_eq=np.array(eq_rhs),
        bounds=[(0, 1)] * n + [(None, None), (0, 1)], method="highs",
    )
    if not result.success or result.x[-1] <= 1e-9:
        return None
    mixture = np.zeros(payoff.shape[1])
    mixture[chosen] = result.x[:n]
    return mixture


def _is_degenerate(a: np.ndarray, b: np.ndarray) -> bool:
    """Find a mixed strategy with more pure best responses than support size."""
    rows, cols = a.shape
    for k in range(1, min(rows - 1, cols) + 1):
        for col_support in combinations(range(cols), k):
            for row_ties in combinations(range(rows), k + 1):
                if _strict_feasible_mixture(a, row_ties, col_support) is not None:
                    return True
    transposed_b = b.T
    for k in range(1, min(cols - 1, rows) + 1):
        for row_support in combinations(range(rows), k):
            for col_ties in combinations(range(cols), k + 1):
                if _strict_feasible_mixture(transposed_b, col_ties, row_support) is not None:
                    return True
    return False


def _is_degenerate_small(a: np.ndarray, b: np.ndarray) -> bool:
    """Closed-form degeneracy test for the at-most-3-by-3 action grid.

    A support of size 1 can be tested directly for tied best responses. With
    three own actions, the only remaining case is an interior mixture of two
    opponent actions that makes all three own actions best responding.
    """
    def one_side(payoff: np.ndarray) -> bool:
        m, n = payoff.shape
        for j in range(n):
            column = payoff[:, j]
            if np.count_nonzero(np.abs(column - np.max(column)) <= 1e-12) > 1:
                return True
        if m == 3 and n >= 2:
            for j, k in combinations(range(n), 2):
                slopes = payoff[:, j] - payoff[:, k]
                intercepts = payoff[:, k]
                candidates = [0.5]
                for x, y in combinations(range(m), 2):
                    denom = slopes[x] - slopes[y]
                    if abs(denom) > 1e-14:
                        candidates.append((intercepts[y] - intercepts[x]) / denom)
                for weight in candidates:
                    if 1e-9 < weight < 1 - 1e-9:
                        values = intercepts + slopes * weight
                        if np.max(values) - np.min(values) <= 1e-12:
                            return True
        return False

    return one_side(a) or one_side(b.T)


def _linear_mixture(payoff: np.ndarray, support_self: tuple[int, ...],
                    support_opponent: tuple[int, ...]) -> np.ndarray | None:
    """Solve unique nondegenerate equal-support indifference equations."""
    if len(support_self) != len(support_opponent):
        return None
    chosen = list(support_opponent)
    first = support_self[0]
    rows = [payoff[i, chosen] - payoff[first, chosen] for i in support_self[1:]]
    matrix = np.vstack(rows + [np.ones(len(chosen))])
    rhs = np.zeros(len(chosen))
    rhs[-1] = 1.0
    try:
        solution = np.linalg.solve(matrix, rhs)
    except np.linalg.LinAlgError:
        return None
    if np.min(solution) <= 1e-9:
        return None
    mixture = np.zeros(payoff.shape[1])
    mixture[chosen] = solution
    return mixture


def _regrets(a: np.ndarray, b: np.ndarray, p: np.ndarray, q: np.ndarray) -> tuple[float, float]:
    row_expected = float(p @ a @ q)
    col_expected = float(p @ b @ q)
    return max(0.0, float(np.max(a @ q)) - row_expected), max(0.0, float(np.max(p @ b)) - col_expected)


def bimatrix_equilibria(a: np.ndarray, b: np.ndarray, epsilon: float = 1e-10) -> tuple[list[tuple[np.ndarray, np.ndarray]], bool]:
    """Enumerate certified representatives; full enumeration only for nondegenerate games."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.ndim != 2 or a.shape != b.shape or 0 in a.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("finite, equal-shaped nonempty payoff matrices required")
    m, n = a.shape
    candidates: list[tuple[np.ndarray, np.ndarray]] = []
    small = m <= 3 and n <= 3
    degenerate = _is_degenerate_small(a, b) if small else _is_degenerate(a, b)

    def add(p: np.ndarray, q: np.ndarray) -> None:
        if min(p) < -1e-9 or min(q) < -1e-9 or abs(sum(p) - 1) > 1e-8 or abs(sum(q) - 1) > 1e-8:
            return
        if max(_regrets(a, b, p, q)) > epsilon:
            return
        if any(np.max(np.abs(p - old_p)) <= 1e-8 and np.max(np.abs(q - old_q)) <= 1e-8 for old_p, old_q in candidates):
            return
        candidates.append((p, q))

    for i in range(m):
        for j in range(n):
            p = np.eye(m)[i]
            q = np.eye(n)[j]
            add(p, q)
    row_subsets = [subset for size in range(1, m + 1) for subset in combinations(range(m), size)]
    col_subsets = [subset for size in range(1, n + 1) for subset in combinations(range(n), size)]
    for row_support in row_subsets:
        for col_support in col_subsets:
            if len(row_support) == len(col_support) == 1:
                continue
            if small and not degenerate:
                if len(row_support) != len(col_support):
                    continue
                q = _linear_mixture(a, row_support, col_support)
            else:
                q = _strict_feasible_mixture(a, row_support, col_support)
            if q is None:
                continue
            p = (_linear_mixture(b.T, col_support, row_support)
                 if small and not degenerate else
                 _strict_feasible_mixture(b.T, col_support, row_support))
            if p is not None:
                add(p, q)
    return candidates, degenerate


def _select(a: np.ndarray, b: np.ndarray, candidates: list[tuple[np.ndarray, np.ndarray]], tie_zero: float) -> tuple[np.ndarray, np.ndarray]:
    pure = [(p, q) for p, q in candidates if np.count_nonzero(p > 1e-9) == np.count_nonzero(q > 1e-9) == 1]
    eligible = pure or candidates
    best_welfare = max(float(p @ (a + b) @ q) for p, q in eligible)
    tied = [(p, q) for p, q in eligible if best_welfare - float(p @ (a + b) @ q) <= tie_zero]
    return min(tied, key=lambda pair: tuple(np.round(pair[0], 12)) + tuple(np.round(pair[1], 12)))


class FiniteSPESolver(Generic[S, A]):
    def __init__(self, game: FiniteGame[S, A], *, epsilon: float = 1e-10, payoff_scale: float = 1.0,
                 tie_zero: float = 1e-12, max_nodes: int = 10000) -> None:
        if epsilon <= 0 or payoff_scale <= 0 or tie_zero < 0 or max_nodes < 1:
            raise ValueError("invalid solver settings")
        self.game = game
        self.epsilon = epsilon
        self.payoff_scale = payoff_scale
        self.tie_zero = tie_zero
        self.max_nodes = max_nodes
        self.visited_nodes = 0
        self._cache: dict[tuple[int, int, Hashable], tuple[tuple[float, float], list[NodeCertificate]]] = {}

    def solve(self, initial_state: S, horizon: int) -> SolveResult:
        if horizon < 1:
            raise ValueError("horizon must be positive")
        self.visited_nodes = 0
        self._cache.clear()
        try:
            value, certificates = self._solve_node(initial_state, horizon, 0, ())
        except _Unsolved as exc:
            return SolveResult("unsolved", None, None, [], str(exc))
        return SolveResult("solved", value, certificates[0], certificates)

    def _solve_node(self, state: S, remaining: int, t: int, history: tuple[int, ...]) -> tuple[tuple[float, float], list[NodeCertificate]]:
        if remaining == 0:
            return (0.0, 0.0), []
        key = (remaining, t, self.game.state_key(state)) if self.game.state_key is not None else None
        cached = self._cache.get(key) if key is not None else None
        if cached is not None:
            value, relative_certificates = cached
            return value, [replace(certificate, history=history + certificate.history)
                           for certificate in relative_certificates]
        self.visited_nodes += 1
        if self.visited_nodes > self.max_nodes:
            raise _Unsolved("finite tree exceeds max_nodes")
        actions_0 = self.game.actions(state, 0, t)
        actions_1 = self.game.actions(state, 1, t)
        if not actions_0 or not actions_1:
            raise _Unsolved("empty action set")
        a = np.empty((len(actions_0), len(actions_1)))
        b = np.empty_like(a)
        descendants: list[NodeCertificate] = []
        for i, action_0 in enumerate(actions_0):
            for j, action_1 in enumerate(actions_1):
                outcomes = self.game.transition(state, action_0, action_1, t)
                if not outcomes or abs(sum(outcome.probability for outcome in outcomes) - 1) > 1e-10:
                    raise _Unsolved("invalid chance distribution")
                value = np.zeros(2)
                for k, outcome in enumerate(outcomes):
                    if outcome.probability < 0:
                        raise _Unsolved("negative chance probability")
                    continuation, child_certificates = self._solve_node(
                        outcome.next_state, remaining - 1, t + 1, history + (i, j, k)
                    )
                    descendants.extend(child_certificates)
                    value += outcome.probability * (np.array(outcome.payoff) + np.array(continuation))
                a[i, j], b[i, j] = value / self.payoff_scale
        candidates, degenerate = bimatrix_equilibria(a, b, self.epsilon)
        if not candidates:
            raise _Unsolved(f"no ε-certified Nash at history {history}")
        p, q = _select(a, b, candidates, self.tie_zero)
        regret_0, regret_1 = _regrets(a, b, p, q)
        certificate = NodeCertificate(history, tuple(float(x) for x in p), tuple(float(x) for x in q),
                                      (float(p @ a @ q * self.payoff_scale), float(p @ b @ q * self.payoff_scale)),
                                      regret_0, regret_1, degenerate, len(candidates))
        certificates = [certificate] + descendants
        if key is not None:
            self._cache[key] = (
                certificate.expected_payoff,
                [replace(item, history=item.history[len(history):]) for item in certificates],
            )
        return certificate.expected_payoff, certificates
