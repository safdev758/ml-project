"""Stage 4: contextual-bandit policies (no neural networks).

All three policies share one building block: a ridge regression per action that predicts
the reward (1 = doctor marks correct) from the context x:
    A_a = lam*I + prior_A_a + sum x x^T,   b_a = prior_b_a + sum r x,   theta_a = A_a^-1 b_a

Every policy is STOCHASTIC and returns the probability of each action, so the probability
of the suggested action (its propensity) is known exactly and saved for off-policy evaluation.
"""
import numpy as np

from src.data.schema import DRUG_CLASSES

N_ACTIONS = len(DRUG_CLASSES)


class RidgeBandit:
    family = "base"

    def __init__(self, lam=1.0, prior=None, prior_weight=0.0, seed=0):
        self.lam, self.prior, self.prior_weight, self.seed = lam, prior, prior_weight, seed

    # ---- learning (batch: the offline session refits from all logged data) ----
    def fit(self, X, actions, rewards):
        X = np.asarray(X, float)
        d = X.shape[1]
        self.A_ = np.stack([self.lam * np.eye(d) for _ in range(N_ACTIONS)])
        self.b_ = np.zeros((N_ACTIONS, d))
        if self.prior is not None and self.prior_weight > 0:
            self.A_ += self.prior_weight * self.prior["A"]
            self.b_ += self.prior_weight * self.prior["b"]
        for a in range(N_ACTIONS):
            m = np.asarray(actions) == a
            if m.any():
                Xa = X[m]
                self.A_[a] += Xa.T @ Xa
                self.b_[a] += Xa.T @ np.asarray(rewards, float)[m]
        self.Ainv_ = np.linalg.inv(self.A_)
        self.theta_ = np.einsum("aij,aj->ai", self.Ainv_, self.b_)
        self.n_ = np.bincount(np.asarray(actions, int), minlength=N_ACTIONS) if len(actions) else np.zeros(N_ACTIONS, int)
        return self

    def mean_and_width(self, X):
        """Predicted reward and its uncertainty sqrt(x^T A^-1 x), shape (n, N_ACTIONS)."""
        X = np.atleast_2d(np.asarray(X, float))
        mu = X @ self.theta_.T
        width = np.sqrt(np.einsum("nd,ade,ne->na", X, self.Ainv_, X).clip(min=0))
        return mu, width

    # ---- acting ----
    def action_probs(self, X, allowed=None):
        raise NotImplementedError

    def recommend(self, x, allowed, rng=None):
        rng = rng or np.random.default_rng()
        p = self.action_probs(np.atleast_2d(x), np.atleast_2d(allowed))[0]
        a = int(rng.choice(N_ACTIONS, p=p))
        mu, width = self.mean_and_width(x)
        return {"action": a, "propensity": float(p[a]), "probs": p, "mean": mu[0], "width": width[0]}

    def describe(self):
        return {"family": self.family, **self.params()}


def _mask(allowed, n):
    return np.ones((n, N_ACTIONS), bool) if allowed is None else np.asarray(allowed, bool)


class EpsGreedy(RidgeBandit):
    family = "eps_greedy"

    def __init__(self, eps=0.1, **kw):
        super().__init__(**kw)
        self.eps = eps

    def params(self):
        return {"eps": self.eps, "lam": self.lam}

    def action_probs(self, X, allowed=None):
        mu, _ = self.mean_and_width(X)
        M = _mask(allowed, len(mu))
        mu = np.where(M, mu, -np.inf)
        k = M.sum(1, keepdims=True)
        P = np.where(M, self.eps / k, 0.0)
        P[np.arange(len(mu)), mu.argmax(1)] += 1 - self.eps
        return P


class LinUCB(RidgeBandit):
    family = "linucb"

    def __init__(self, alpha=0.5, temp=0.05, **kw):
        super().__init__(**kw)
        self.alpha, self.temp = alpha, temp

    def params(self):
        return {"alpha": self.alpha, "lam": self.lam}

    def action_probs(self, X, allowed=None):
        mu, w = self.mean_and_width(X)
        M = _mask(allowed, len(mu))
        s = np.where(M, (mu + self.alpha * w) / self.temp, -np.inf)
        s -= s.max(1, keepdims=True)
        e = np.where(M, np.exp(s), 0.0)
        return e / e.sum(1, keepdims=True)


class Thompson(RidgeBandit):
    """Linear Thompson sampling. For a given x, each action's sampled score is
    N(theta_a.x, v^2 x^T A_a^-1 x), so the probability of each action being the
    argmax is estimated with cheap scalar draws."""
    family = "thompson"

    def __init__(self, v=0.25, n_draws=300, **kw):
        super().__init__(**kw)
        self.v, self.n_draws = v, n_draws

    def params(self):
        return {"v": self.v, "lam": self.lam}

    def action_probs(self, X, allowed=None):
        mu, w = self.mean_and_width(X)
        M = _mask(allowed, len(mu))
        rng = np.random.default_rng(self.seed)
        z = rng.standard_normal((self.n_draws, *mu.shape))
        draws = mu[None] + self.v * w[None] * z
        draws = np.where(M[None], draws, -np.inf)
        win = draws.argmax(2)  # (S, n)
        P = np.stack([(win == a).mean(0) for a in range(N_ACTIONS)], 1)
        P = np.where(M, P + 1e-3, 0.0)  # floor so no allowed action has propensity 0
        return P / P.sum(1, keepdims=True)


class FixedPolicy:
    """Baseline that always picks a fixed action per subtype (e.g. most prescribed in NHANES)."""
    family = "popularity"

    def __init__(self, by_subtype, subtype_slice):
        self.by_subtype, self.subtype_slice = by_subtype, subtype_slice

    def params(self):
        return {}

    def describe(self):
        return {"family": self.family}

    def action_probs(self, X, allowed=None):
        X = np.atleast_2d(X)
        M = _mask(allowed, len(X))
        sub = X[:, self.subtype_slice].argmax(1)
        P = np.zeros((len(X), N_ACTIONS))
        for i, s in enumerate(sub):
            order = self.by_subtype[int(s)]
            a = next((a for a in order if M[i, a]), int(np.argmax(M[i])))
            P[i, a] = 1.0
        return P


def candidate_grid(prior=None, prior_weight=0.0):
    """The 27 candidates fitted every night: 3 families x 3 settings x 3 ridge lambdas."""
    out = []
    for lam in (0.1, 1.0, 10.0):
        kw = {"lam": lam, "prior": prior, "prior_weight": prior_weight}
        out += [EpsGreedy(eps=e, **kw) for e in (0.05, 0.1, 0.2)]
        out += [LinUCB(alpha=a, **kw) for a in (0.25, 0.5, 1.0)]
        out += [Thompson(v=v, **kw) for v in (0.1, 0.25, 0.5)]
    return out
