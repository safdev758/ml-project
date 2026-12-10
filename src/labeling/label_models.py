"""Stage 2b: label models that turn the LF votes into subtype probabilities.

Three models, all numpy (no neural network):
  MajorityVote, WeightedMajorityVote, DawidSkene (EM).
predict_proba(L) returns (n, K) probabilities; rows with no vote get NaN.
"""
import numpy as np

ABSTAIN = -1


def _counts(L, K, weights=None):
    n, m = L.shape
    C = np.zeros((n, K))
    w = np.ones(m) if weights is None else weights
    for j in range(m):
        v = L[:, j] != ABSTAIN
        np.add.at(C, (np.where(v)[0], L[v, j]), w[j])
    return C


class MajorityVote:
    def __init__(self, K):
        self.K = K

    def fit(self, L):
        return self

    def predict_proba(self, L):
        C = _counts(L, self.K)
        tot = C.sum(1, keepdims=True)
        P = np.divide(C, tot, out=np.full_like(C, np.nan), where=tot > 0)
        return P


class WeightedMajorityVote:
    """Each LF is weighted by its log-odds accuracy against the majority vote where it overlaps."""

    def __init__(self, K):
        self.K = K

    def fit(self, L):
        mv = MajorityVote(self.K).predict_proba(L)
        ok = ~np.isnan(mv).any(1)
        top = np.where(ok, np.nanargmax(np.nan_to_num(mv, nan=-1), 1), -1)
        # tie -> not used
        sorted_p = np.sort(np.nan_to_num(mv, nan=0), 1)
        clear = ok & (sorted_p[:, -1] > sorted_p[:, -2])
        acc = []
        for j in range(L.shape[1]):
            v = (L[:, j] != ABSTAIN) & clear & ((L != ABSTAIN).sum(1) > 1)
            a = (L[v, j] == top[v]).mean() if v.sum() >= 5 else 0.7
            acc.append(np.clip(a, 0.05, 0.95))
        self.acc_ = np.array(acc)
        self.w_ = np.log(self.acc_ / (1 - self.acc_)).clip(min=0.05)
        return self

    def predict_proba(self, L):
        C = _counts(L, self.K, self.w_)
        has = (L != ABSTAIN).any(1)
        Z = np.exp(C - C.max(1, keepdims=True))
        P = Z / Z.sum(1, keepdims=True)
        P[~has] = np.nan
        return P


class DawidSkene:
    """One-coin Dawid-Skene, fitted by EM.

    Each LF j has one accuracy a_j: P(says k | true k) = a_j, and the remaining mass is
    spread evenly over the other subtypes. The full confusion-matrix version is not
    identifiable here because every LF only ever votes for ONE subtype: EM then swaps
    labels and collapses everything into one class (we observed exactly that). A Beta
    prior keeps a_j above chance. Abstains carry no information.
    """

    def __init__(self, K, n_iter=200, prior_a=7.0, prior_b=3.0, pi_smooth=10.0, tol=1e-7):
        self.K, self.n_iter, self.tol = K, n_iter, tol
        self.prior_a, self.prior_b, self.pi_smooth = prior_a, prior_b, pi_smooth

    def _theta(self, j):
        K, a = self.K, self.acc_[j]
        t = np.full((K, K), (1 - a) / (K - 1))
        np.fill_diagonal(t, a)
        return t

    def _posterior(self, L):
        n, m = L.shape
        logp = np.tile(np.log(self.pi_), (n, 1))
        for j in range(m):
            v = L[:, j] != ABSTAIN
            logp[v] += np.log(self._theta(j)[:, L[v, j]]).T
        logp -= logp.max(1, keepdims=True)
        P = np.exp(logp)
        return P / P.sum(1, keepdims=True)

    def fit(self, L):
        n, m = L.shape
        K = self.K
        n_votes = (L != ABSTAIN).sum(1)
        has = n_votes > 0
        multi = n_votes > 1  # accuracy is only identifiable where LFs overlap
        T = MajorityVote(K).predict_proba(L)
        T = np.where(np.isnan(T), 1.0 / K, T)
        # class prior fixed at the majority-vote balance: learning it too lets EM
        # pull every single-vote patient into the two largest classes
        self.pi_ = (T[has].sum(0) + self.pi_smooth) / (has.sum() + K * self.pi_smooth)
        prev = None
        for _ in range(self.n_iter):
            # M-step: one accuracy per LF (MAP with Beta prior), on overlapping patients
            acc = []
            for j in range(m):
                v = np.where((L[:, j] != ABSTAIN) & multi)[0]
                hit = T[v, L[v, j]].sum()
                acc.append((hit + self.prior_a - 1) / (len(v) + self.prior_a + self.prior_b - 2))
            self.acc_ = np.clip(np.array(acc), 1.0 / K + 1e-3, 0.999)
            # E-step
            T = self._posterior(L)
            if prev is not None and np.abs(T - prev).max() < self.tol:
                break
            prev = T
        return self

    def predict_proba(self, L):
        P = self._posterior(L)
        P[~(L != ABSTAIN).any(1)] = np.nan
        return P


MODELS = {"majority": MajorityVote, "weighted": WeightedMajorityVote, "dawid_skene": DawidSkene}


def leave_one_lf_out(model_name, L, K):
    """Selection criterion with no gold labels: refit without LF j and check how often
    the model agrees with LF j's own votes. Averaged over LFs."""
    scores = []
    for j in range(L.shape[1]):
        v = L[:, j] != ABSTAIN
        if v.sum() < 5:
            continue
        Lm = np.delete(L, j, axis=1)
        P = MODELS[model_name](K).fit(Lm).predict_proba(Lm)
        ok = v & ~np.isnan(P).any(1)
        if ok.sum() == 0:
            continue
        scores.append((P[ok].argmax(1) == L[ok, j]).mean())
    return float(np.mean(scores))
