"""Faster gradients for the pilot trainers, from outside svsim (no file of the simulator changes).

The two trainers (learn.setnet.SetNet.fit behind analysis/scaling/train_mid.py, and learn.setpolicy.SetPolicy.fit)
spend their time in three places on one core: the pooling sum (a float64 cumsum over every token of the batch), a
dense cards x tokens one-hot product for W1s's gradient, and the matrix products themselves. This file swaps those
for the same arithmetic done another way, and leaves the fit loops (Adam, the checkpoint, early stopping, the saved
npz) exactly as they are:

  --backend numpy   the pooling sum and the per-card and per-move sums by one np.bincount each
  --backend torch   forward in float64 on a device (cuda when there is one), backward by autograd from the same
                    dz the numpy code starts from; the l2 term added as there

Neither is bitwise the original (sums are taken in another order; differences are near 1e-12 relative), so a net
trained through here is a new net: `check-net` / `check-prior` compare gradients batch by batch against the original
code, and a trained net still has to pass its gate. On the CPU (numpy, or torch with one thread) a fit is the same
from run to run; on cuda the device's sums are not, so two runs differ in their last bits and a fit resumed from a
checkpoint is no longer bitwise the uninterrupted one. A net saved through here says so in its info ("fastgrads").

Measured 2026-12-07 on a cloud CPU (one thread, 4 shards of egg/DRAGON-1 self-play, batch 256; no GPU there):
value net per step 49-57 ms -> numpy 29 ms, torch 16-20 ms; prior 60-65 ms -> numpy 42 ms, torch 37 ms; largest
relative gradient difference 4e-12 (value net) and 1e-13 (prior); a 7-epoch value fit and a 6-epoch prior fit give
the original's train and validation numbers to all 5 logged decimals and weights within 1.3e-12.

    python analysis/scaling/fastgrads.py --backend numpy script analysis/scaling/train_mid.py ARGS...
    python analysis/scaling/fastgrads.py --backend torch module svsim.learn.setpolicy fit ARGS...
    python analysis/scaling/fastgrads.py --backend torch check-net --tokens TOK --mid-dir MID --end BASE:K --mid BASE:K
    python analysis/scaling/fastgrads.py --backend torch check-prior --data DEC --cards CARDS --shards S ... --init NET
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")     # as train_mid.py: set before numpy is imported

import argparse      # noqa: E402
import runpy         # noqa: E402
import sys           # noqa: E402
import time          # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import svsim.learn.setnet as SN       # noqa: E402
import svsim.learn.setpolicy as SP    # noqa: E402

NZ = SN.NZ
_ORIG = {"segsum": SN._segsum, "net_grads": SN.SetNet.grads, "net_backward": SN.SetNet.backward,
         "pol_grads": SP.SetPolicy.grads}


# --- numpy: the same sums another way ---------------------------------------------------------------------------

def index_sum(n: int, idx: np.ndarray, X: np.ndarray) -> np.ndarray:
    """out[i] = sum of the rows X[t] with idx[t] == i, [n, d] (np.add.at(out, idx, X), and onehot @ X): one
    bincount over the flattened array, which is several times faster than reduceat along the rows."""
    d = X.shape[1]
    if len(idx) == 0:
        return np.zeros((n, d))
    flat = (np.asarray(idx, dtype=np.intp)[:, None] * d + np.arange(d, dtype=np.intp)).ravel()
    return np.bincount(flat, weights=np.ascontiguousarray(X, dtype=np.float64).ravel(), minlength=n * d).reshape(n, d)


def segsum(H: np.ndarray, w: np.ndarray, seg: np.ndarray, nseg: int) -> np.ndarray:
    """learn.setnet._segsum: sum of w_t * H_t per segment, [nseg, d], empty segments 0."""
    return index_sum(nseg, seg, H * w[:, None])


def net_backward_np(self, batch, kept, dz, l2: float = 0.0) -> dict:
    """SetNet.backward with W1s's gradient from a per-card sum (no dense one-hot); the other lines are its lines."""
    hand = batch[5] if len(batch) > 5 else None
    if hand is not None or self.xcols or type(self) is not SN.SetNet:      # the plain value net only
        return _ORIG["net_backward"](self, batch, kept, dz, l2)
    cards, dyn, count, seg, glob = batch[:5]
    B = glob.shape[0]
    S, H1, H2, U, Z1, Z2 = kept[:6]
    dact = SN._dact
    g = {}
    g["v3"], g["c3"] = Z2.T @ dz, np.array([dz.sum()])
    dZ2 = np.outer(dz, self.v3) * dact(Z2, self.slope)
    g["V2"], g["c2"] = Z1.T @ dZ2, dZ2.sum(0)
    dZ1 = (dZ2 @ self.V2.T) * dact(Z1, self.slope)
    g["V1"], g["c1"] = U.T @ dZ1, dZ1.sum(0)
    dU = dZ1 @ self.V1.T
    dP = dU[:, :NZ * self.phi[1]].reshape(B * NZ, self.phi[1])
    dH2 = dP[seg] * count[:, None] * dact(H2, self.slope)
    g["W2"], g["b2"] = H1.T @ dH2, dH2.sum(0)
    dA1 = (dH2 @ self.W2.T) * dact(H1, self.slope)
    g["W1d"], g["b1"] = dyn.T @ dA1, dA1.sum(0)
    g["W1s"] = S.T @ index_sum(len(S), cards, dA1)
    if l2:
        for k in ("W1s", "W1d", "W2", "V1", "V2", "v3"):
            g[k] = g[k] + 2 * l2 * getattr(self, k)
    return g


def pol_grads_np(self, b: dict, l2: float = 0.0, freeze: bool = False):
    """SetPolicy.grads with its three np.add.at sums by index_sum; the other lines are its lines."""
    if type(self) is not SP.SetPolicy:
        return _ORIG["pol_grads"](self, b, l2, freeze)
    B = b["glob"].shape[0]
    s, (S, H1, H2, U, Z1, Z2, Mv, Ah) = self.forward(b, keep=True)
    p = SP.seg_softmax(s, b["mstart"])
    pi = b["pi"]
    loss = float(-np.sum(pi * np.log(p + 1e-12)) / B)
    g = {}
    ds = (p - pi) / B
    g["w"] = Ah.T @ ds
    dA = np.outer(ds, self.w) * (Ah > 0)
    g["bh"] = dA.sum(0)
    g["A"] = Z2[b["mpos"]].T @ dA
    g["M"] = Mv.T @ dA
    if l2:
        for k in ("A", "M", "w"):
            g[k] = g[k] + 2 * l2 * getattr(self, k)
    if freeze:
        return loss, g
    dMv = dA @ self.M.T
    h2 = self.phi[1]
    off = len(SP.KINDS) + len(SP.TARGET_KINDS) + len(SP.EXTRAS)
    rows = np.concatenate([b["src"], b["tgt"]])
    vals = np.concatenate([dMv[:, off:off + h2], dMv[:, off + h2:off + 2 * h2]])
    ok = rows >= 0
    dH2 = index_sum(len(H2), rows[ok], vals[ok])
    dZ2 = index_sum(len(Z2), b["mpos"], dA @ self.A.T)
    dZ2 *= Z2 > 0
    g["V2"], g["c2"] = Z1.T @ dZ2, dZ2.sum(0)
    dZ1 = (dZ2 @ self.V2.T) * (Z1 > 0)
    g["V1"], g["c1"] = U.T @ dZ1, dZ1.sum(0)
    dP = (dZ1 @ self.V1.T)[:, :NZ * h2].reshape(B * NZ, h2)
    dH2 = (dH2 + dP[b["seg"]] * b["count"][:, None]) * (H2 > 0)
    g["W2"], g["b2"] = H1.T @ dH2, dH2.sum(0)
    dA1 = (dH2 @ self.W2.T) * (H1 > 0)
    g["W1d"], g["b1"] = b["dyn"].T @ dA1, dA1.sum(0)
    g["W1s"] = S.T @ index_sum(len(S), b["cards"], dA1)
    if l2:
        for k in ("W1s", "W1d", "W2", "V1", "V2"):
            g[k] = g[k] + 2 * l2 * getattr(self, k)
    return loss, g


# --- torch: forward on a device, backward by autograd -----------------------------------------------------------

_T = {"torch": None, "device": None, "S": {}}


def _torch(device: str | None = None):
    if _T["torch"] is None:
        import torch
        torch.set_num_threads(int(os.environ.get("FASTGRADS_TORCH_THREADS", "1")))
        _T["torch"] = torch
        _T["device"] = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    return _T["torch"], _T["device"]


def _f64(a):
    torch, dev = _torch()
    return torch.from_numpy(np.ascontiguousarray(a, dtype=np.float64)).to(dev)


def _i64(a):
    torch, dev = _torch()
    return torch.from_numpy(np.ascontiguousarray(a, dtype=np.int64)).to(dev)


def _table(model):
    """The model's standardized static table on the device; rebuilt when the table or its standardization changes."""
    key = (id(model.static), id(model.smean), id(model.sstd), model.static.shape)
    hit = _T["S"].get(id(model))
    if hit is None or hit[0] != key:
        hit = (key, _f64(model._S()))
        _T["S"][id(model)] = hit
    return hit[1]


def _params(model, keys):
    """(the parameters `keys` as views of one flat leaf tensor, the leaf, each one's slice)."""
    torch, dev = _torch()
    arrs = [np.asarray(getattr(model, k), dtype=np.float64) for k in keys]
    flat = torch.from_numpy(np.concatenate([a.ravel() for a in arrs])).to(dev).requires_grad_(True)
    out, spans, at = {}, {}, 0
    for k, a in zip(keys, arrs):
        out[k] = flat[at:at + a.size].view(a.shape)
        spans[k] = (at, at + a.size, a.shape)
        at += a.size
    return out, flat, spans


def _unflat(grad, spans) -> dict:
    g = grad.detach().cpu().numpy()
    return {k: g[a:b].reshape(shape).copy() for k, (a, b, shape) in spans.items()}


def _act_t(x, slope: float):
    torch, _ = _torch()
    return torch.relu(x) if slope == 0.0 else torch.nn.functional.leaky_relu(x, slope)


def _trunk_t(P, S, cards, dyn, count, seg, glob, slope: float):
    """phi, the zone sums and rho's two hidden layers (SetNet.forward / SetPolicy.forward up to Z2); also H2."""
    torch, dev = _torch()
    B = glob.shape[0]
    H1 = _act_t((S @ P["W1s"]).index_select(0, cards) + dyn @ P["W1d"] + P["b1"], slope)   # index_select: its
    # backward is an index_add; x[idx]'s is index_put(accumulate), many times slower
    H2 = _act_t(H1 @ P["W2"] + P["b2"], slope)
    pooled = torch.zeros((B * NZ, H2.shape[1]), dtype=torch.float64, device=dev)
    pooled = pooled.index_add(0, seg, H2 * count[:, None]).reshape(B, -1)
    U = torch.cat([pooled, glob], dim=1)
    Z1 = _act_t(U @ P["V1"] + P["c1"], slope)
    Z2 = _act_t(Z1 @ P["V2"] + P["c2"], slope)
    return H2, Z2


def net_grads_torch(self, batch, y, l2: float = 0.0):
    """SetNet.grads: the same loss and the same gradient (dz = (p - y) / B into the outputs, l2's term added)."""
    if len(batch) > 5 or self.xcols or self.ophand or type(self) is not SN.SetNet:     # the plain value net only
        return _ORIG["net_grads"](self, batch, y, l2)
    torch, dev = _torch()
    cards, dyn, count, seg, glob = batch[:5]
    B = glob.shape[0]
    P, flat, spans = _params(self, self.PARAMS)
    _, Z2 = _trunk_t(P, _table(self), _i64(cards), _f64(dyn), _f64(count), _i64(seg), _f64(glob), self.slope)
    z = Z2 @ P["v3"] + P["c3"][0]
    with torch.no_grad():
        yt = _f64(y)
        p = 1 / (1 + torch.exp(-torch.clamp(z, -30, 30)))
        loss = float(torch.mean(-(yt * torch.log(p + 1e-12) + (1 - yt) * torch.log(1 - p + 1e-12))))
        dz = (p - yt) / B
    (grad,) = torch.autograd.grad(z, flat, grad_outputs=dz)
    g = _unflat(grad, spans)
    if l2:
        for k in ("W1s", "W1d", "W2", "V1", "V2", "v3"):
            g[k] = g[k] + 2 * l2 * getattr(self, k)
    return loss, g


def pol_grads_torch(self, b: dict, l2: float = 0.0, freeze: bool = False):
    """SetPolicy.grads: the same loss and gradient (ds = (p - pi) / B into the moves' scores, l2's term added)."""
    if type(self) is not SP.SetPolicy:
        return _ORIG["pol_grads"](self, b, l2, freeze)
    torch, dev = _torch()
    B = b["glob"].shape[0]
    keys = SP.HEAD if freeze else self.PARAMS
    P, flat, spans = _params(self, self.PARAMS)
    if freeze:                                         # the trunk is not fitted: no gradient through it
        P = {k: (v if k in SP.HEAD else v.detach()) for k, v in P.items()}
    H2, Z2 = _trunk_t(P, _table(self), _i64(b["cards"]), _f64(b["dyn"]), _f64(b["count"]), _i64(b["seg"]),
                      _f64(b["glob"]), 0.0)
    n = len(b["kind"])
    nk, ntk = len(SP.KINDS), len(SP.TARGET_KINDS)
    oh = torch.zeros((n, nk + ntk), dtype=torch.float64, device=dev)
    rows = torch.arange(n, device=dev)
    oh[rows, _i64(b["kind"])] = 1.0
    oh[rows, nk + _i64(b["tkind"])] = 1.0
    Hx = torch.cat([H2, torch.zeros((1, H2.shape[1]), dtype=torch.float64, device=dev)])     # last row: no card
    src, tgt = _i64(b["src"]), _i64(b["tgt"])
    last = H2.shape[0]
    Mv = torch.cat([oh, _f64(b["extras"]), Hx.index_select(0, torch.where(src >= 0, src, last)),
                    Hx.index_select(0, torch.where(tgt >= 0, tgt, last))], dim=1)
    mpos = _i64(b["mpos"])
    Ah = torch.relu(Z2.index_select(0, mpos) @ P["A"] + Mv @ P["M"] + P["bh"])
    s = Ah @ P["w"]
    with torch.no_grad():
        pi = _f64(b["pi"])
        mx = torch.full((B,), -float("inf"), dtype=torch.float64, device=dev).scatter_reduce(0, mpos, s, "amax")
        e = torch.exp(s - mx[mpos])
        tot = torch.zeros(B, dtype=torch.float64, device=dev).index_add(0, mpos, e)
        p = e / tot[mpos]
        loss = float(-torch.sum(pi * torch.log(p + 1e-12)) / B)
        ds = (p - pi) / B
    (grad,) = torch.autograd.grad(s, flat, grad_outputs=ds)
    g = {k: v for k, v in _unflat(grad, spans).items() if k in keys}
    if l2:
        for k in ("A", "M", "w") + (() if freeze else ("W1s", "W1d", "W2", "V1", "V2")):
            g[k] = g[k] + 2 * l2 * getattr(self, k)
    return loss, g


# --- switching ---------------------------------------------------------------------------------------------------

def install(backend: str, device: str | None = None) -> str:
    """Swap the trainers' gradients (and the pooling sum everywhere) for `backend`'s; what was installed, in words."""
    SN._segsum = segsum
    SP._segsum = segsum
    if backend == "numpy":
        SN.SetNet.backward = net_backward_np
        SP.SetPolicy.grads = pol_grads_np
        return "fastgrads: numpy (bincount sums)"
    if backend == "torch":
        torch, dev = _torch(device)
        SN.SetNet.grads = net_grads_torch
        SP.SetPolicy.grads = pol_grads_torch
        name = torch.cuda.get_device_name(0) if dev.type == "cuda" else "cpu"
        return f"fastgrads: torch {torch.__version__} on {dev} ({name}), float64"
    raise SystemExit("--backend numpy or torch")


def stamp(what: str) -> None:
    """A net saved from here on says in its info that its fit went through this file (info "fastgrads")."""
    for cls in (SN.SetNet, SP.SetPolicy):
        def save(self, path, _save=cls.save):
            self.info = {**self.info, "fastgrads": what}
            return _save(self, path)
        cls.save = save


def restore() -> None:
    SN._segsum = SP._segsum = _ORIG["segsum"]
    SN.SetNet.grads, SN.SetNet.backward = _ORIG["net_grads"], _ORIG["net_backward"]
    SP.SetPolicy.grads = _ORIG["pol_grads"]


# --- checks ------------------------------------------------------------------------------------------------------

def _worst(a: dict, b: dict) -> tuple[float, str]:
    """The largest |a - b| / (largest |a| of that array) over the arrays, and its array's name."""
    worst, name = 0.0, ""
    for k in a:
        if a[k].shape != b[k].shape:
            raise SystemExit(f"{k}: shapes {a[k].shape} and {b[k].shape}")
        d = float(np.abs(a[k] - b[k]).max()) / max(float(np.abs(a[k]).max()), 1e-300)
        if d > worst:
            worst, name = d, k
    return worst, name


def _adam_steps(model, keys, step_grads, n: int, lr: float = 1e-3) -> None:
    """A few Adam steps (the fit's update), so the gradients are compared at trained-looking weights too."""
    m = {k: np.zeros_like(getattr(model, k)) for k in keys}
    v = {k: np.zeros_like(getattr(model, k)) for k in keys}
    for t in range(1, n + 1):
        _, g = step_grads(t)
        for k in keys:
            m[k] = 0.9 * m[k] + 0.1 * g[k]
            v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
            setattr(model, k, getattr(model, k) - lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8))


def _report(tag: str, rows: list, t_old: float, t_new: float, what: str) -> None:
    worst = max(rows, key=lambda r: r[0])
    loss = max(r[2] for r in rows)
    print(f"{tag}: {len(rows)} batches; largest relative gradient difference {worst[0]:.3e} (in {worst[1]}); "
          f"largest loss difference {loss:.3e}")
    print(f"{tag}: per step, original {1000 * t_old / len(rows):.1f} ms, {what} {1000 * t_new / len(rows):.1f} ms "
          f"({t_old / t_new:.2f}x)")
    if worst[0] > 1e-8 or loss > 1e-10:
        raise SystemExit(f"{tag}: the gradients differ by more than rounding")


def check_net(args, backend: str, what: str) -> None:
    from svsim.learn import midrows as MR
    sys.path.insert(0, str(ROOT / "analysis" / "scaling"))
    tok, mid = Path(args.tokens), Path(args.mid_dir)
    seeds = lambda specs: [int(s.split(":")[0]) + 2 * j for s in specs for j in range(int(s.split(":")[1]))]  # noqa: E731
    end_files = [tok / f"tok-{s}.npz" for s in seeds(args.end)]
    mid_files = [mid / f"mid-{s}.npz" for s in seeds(args.mid)]
    n_end = sum(len(np.load(f)["result"]) for f in end_files)
    n_mid = sum(len(np.load(f)["result"]) for f in mid_files)
    train, valid = MR.phase_split(end_files, mid_files, tok / "cards.npz", every=20, mid_rate=min(1.0, n_end / n_mid),
                                  seed=0)
    if args.net:
        net = SN.SetNet.load(args.net)
        index = {int(c): i for i, c in enumerate(net.card_ids)}
        train.cards = np.asarray([index[int(c)] for c in train.card_ids], dtype=np.int32)[train.cards]
    else:
        net = SN.SetNet(train.static.shape[1], seed=0, flag=True)
        net.set_cards(train.card_ids, train.static, np.bincount(train.cards, minlength=len(train.card_ids)) + 1)
    y = train.result.astype(np.float64)
    rng = np.random.default_rng(0)
    batches = [rng.choice(train.n, size=min(args.batch, train.n), replace=False) for _ in range(args.batches)]
    restore()
    _adam_steps(net, net.PARAMS, lambda t: net.grads(net._batch(train, batches[t % len(batches)]), y[batches[t % len(batches)]], 1e-5),
                0 if args.net else args.warm)
    made = [net._batch(train, idx) for idx in batches]
    t0 = time.perf_counter()
    old = [net.grads(b, y[idx], 1e-5) for b, idx in zip(made, batches)]
    t_old = time.perf_counter() - t0
    install(backend, args.device)
    net.grads(made[0], y[batches[0]], 1e-5)                # the first call pays the device's start-up
    t0 = time.perf_counter()
    new = [net.grads(b, y[idx], 1e-5) for b, idx in zip(made, batches)]
    t_new = time.perf_counter() - t0
    rows = [_worst(a[1], b[1]) + (abs(a[0] - b[0]),) for a, b in zip(old, new)]
    p_new = net.predict(valid)
    restore()
    p_old = net.predict(valid)
    print(f"value net: {train.n} training rows, {valid.n} validation rows, batch {args.batch}; "
          f"largest difference of a validation prediction {float(np.abs(p_old - p_new).max()):.3e}")
    _report("value net", rows, t_old, t_new, what)


def check_prior(args, backend: str, what: str) -> None:
    files = [Path(args.data) / f"dec-{s}.npz" for s in args.shards]
    train, valid = SP.Decisions.split(files, args.cards)
    train.sharpen(args.tau)
    valid.sharpen(args.tau)
    net = SN.SetNet.load(args.init)
    pol = SP.SetPolicy.from_value_net(net, seed=0)
    pol.card_ids, pol.static = train.card_ids, train.static.astype(np.float64)
    rng = np.random.default_rng(0)
    batches = [np.sort(rng.choice(train.n, size=min(args.batch, train.n), replace=False)) for _ in range(args.batches)]
    restore()
    _adam_steps(pol, pol.PARAMS, lambda t: pol.grads(train.batch(batches[t % len(batches)]), 1e-5, False), args.warm)
    made = [train.batch(idx) for idx in batches]
    for freeze in (False, True):
        restore()
        t0 = time.perf_counter()
        old = [pol.grads(b, 1e-5, freeze) for b in made]
        t_old = time.perf_counter() - t0
        install(backend, args.device)
        pol.grads(made[0], 1e-5, freeze)
        t0 = time.perf_counter()
        new = [pol.grads(b, 1e-5, freeze) for b in made]
        t_new = time.perf_counter() - t0
        rows = [_worst(a[1], b[1]) + (abs(a[0] - b[0]),) for a, b in zip(old, new)]
        _report("prior (head only)" if freeze else "prior", rows, t_old, t_new, what)
    ce_new = pol.cross_entropy(valid)
    restore()
    ce_old = pol.cross_entropy(valid)
    print(f"prior: {train.n} training decisions, {valid.n} validation decisions; validation cross entropy "
          f"{ce_old:.9f} (original) and {ce_new:.9f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backend", choices=("numpy", "torch"), default="numpy")
    ap.add_argument("--device", default=None, help="torch's device (default: cuda when there is one)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("script", help="run a script (train_mid.py) with the fast gradients")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s = sub.add_parser("module", help="run a module's main() (svsim.learn.setpolicy) with the fast gradients")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    s = sub.add_parser("check-net", help="the value net's gradients against the original code, batch by batch")
    s.add_argument("--tokens", required=True)
    s.add_argument("--mid-dir", required=True)
    s.add_argument("--end", action="append", required=True, metavar="BASE:K")
    s.add_argument("--mid", action="append", required=True, metavar="BASE:K")
    s.add_argument("--net", default=None, help="a trained net to compare at (default: a fresh one after --warm steps)")
    s = sub.add_parser("check-prior", help="the prior's gradients against the original code, batch by batch")
    s.add_argument("--data", required=True)
    s.add_argument("--cards", required=True)
    s.add_argument("--shards", type=int, nargs="+", required=True)
    s.add_argument("--init", required=True)
    s.add_argument("--tau", type=float, default=0.5)
    for s in (sub.choices["check-net"], sub.choices["check-prior"]):
        s.add_argument("--batch", type=int, default=256)
        s.add_argument("--batches", type=int, default=20)
        s.add_argument("--warm", type=int, default=60, help="Adam steps before the comparison")
    args = ap.parse_args()
    if args.cmd in ("check-net", "check-prior"):
        what = install(args.backend, args.device)
        print(what, flush=True)
        (check_net if args.cmd == "check-net" else check_prior)(args, args.backend, what.split(":", 1)[1].strip())
        return
    if not args.rest:
        raise SystemExit("give the script or module and its arguments")
    what = install(args.backend, args.device)
    print(what, flush=True)
    stamp(what.split(":", 1)[1].strip())
    if args.cmd == "script":
        sys.argv = args.rest
        runpy.run_path(args.rest[0], run_name="__main__")
    else:
        if args.rest[0] != "svsim.learn.setpolicy":
            raise SystemExit("module: svsim.learn.setpolicy")
        sys.argv = ["svsim.learn.setpolicy"] + args.rest[1:]
        SP.main()


if __name__ == "__main__":
    main()
