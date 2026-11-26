"""Least squares, pseudo-inverses and SVDs that hold in Blender's numpy (run fix_dlascl, handover 22.11.2026).

Blender's numpy is built without OpenBLAS: its LAPACK is numpy's own lapack_lite (np.show_config: lapack "lapack";
4.5.3, 5.2.3 and 5.3 alike). Its dgelsd / dgesdd fail on some matrices that are well posed: the chain run of the frog
33320 (sets 10224-1, 10218-1, 10264-1), 32 x 32, singular values 0.33 to 1.0, raised "On entry to DLASCL parameter
number 4 had an illegal value"; the same matrix scaled, transposed or with a 2-d right side gave NaN or 1e145 without
a word, and its SVD with vectors "SVD did not converge". The system's numpy (OpenBLAS) solves it; qr, solve and eigh
in Blender do too. So no answer of lapack's is taken unseen:

    lstsq   lapack's answer when it is finite and solves the problem (the normal equations hold, `holds`); else QR
            (Householder, then the triangle R solved) when the matrix has full column rank; else no fit
    pinv    lapack's when it is finite and A P A = A holds; else QR (P = R^-1 Q^T, full column rank); else none
    svd     per matrix of a stack: lapack's when it is finite, U has orthonormal columns and U S V^T = A; else
            through the eigenvalues of A^T A (eigh); else none

A fallback is counted per process in EVENTS (`take` hands the counts to a report: solve_fallback, solve_unfit) and
printed once per place of call. Nothing here changes an answer lapack got right: every check reads lapack's result as it is.
"""
from collections import Counter

import numpy as np

SOLVE_TOL = 1e-6            # an answer holds when its defining equations are met to this share of their scale
EVENTS = Counter()          # (place, "qr" | "eigh" | "unfit") -> count, this process, since the last take()
_SAID = set()
# how lapack_lite fails: ValueError (its xerbla: "On entry to DLASCL ..."), LinAlgError ("SVD did not converge"), and
# SystemError - the LinAlgError raised while xerbla's ValueError was still set (5.3, the frog's matrix, fifth call)
_LAPACK_ERRORS = (ValueError, np.linalg.LinAlgError, SystemError)


def _note(site, how):
    if site is None:                                # the caller counts its own fallbacks (shrink.fit_chains)
        return
    EVENTS[(site, how)] += 1
    if (site, how) not in _SAID:
        _SAID.add((site, how))
        print(f"Renderbricker: {site}: numpy's lapack failed - "
              f"{'no fit, going on without it' if how == 'unfit' else 'solved by ' + how}", flush=True)


def take():
    """The fallbacks counted since the last call, as report keys - solve_fallback (solved another way), solve_unfit
    (no fit) - only those that happened; the count reset."""
    out = {}
    for (_site, how), n in EVENTS.items():
        key = "solve_unfit" if how == "unfit" else "solve_fallback"
        out[key] = out.get(key, 0) + n
    EVENTS.clear()
    return out


def holds(M, rhs, a):
    """`a` solves |M a - rhs|^2 -> min: finite, and the normal equations M^T (M a - rhs) = 0 hold within SOLVE_TOL of
    their scale (|M|^2 |a| + |M| |rhs|)."""
    if not np.isfinite(a).all():
        return False
    nm = np.linalg.norm(M)
    g = M.T @ (M @ a - rhs)
    return np.abs(g).max(initial=0.0) <= SOLVE_TOL * (nm * nm * np.linalg.norm(a) + nm * np.linalg.norm(rhs)) + 1e-300


def _full_rank_qr(M):
    """(Q, R) of M when R's diagonal has no zero (full column rank, as many rows as columns or more), else None."""
    if M.shape[0] < M.shape[1]:
        return None
    Q, R = np.linalg.qr(M)
    dia = np.abs(np.diag(R))
    if len(dia) and dia.min() > np.finfo(float).eps * max(M.shape) * dia.max():
        return Q, R
    return None


def lstsq(M, rhs, site=None):
    """The least-squares solution of M a = rhs, checked. Returns (a, how): how "lstsq" - numpy's lstsq, the answer as it
    always was; "qr" - lstsq failed and QR solved it; (None, None) - no fit (lstsq failed and M is rank-deficient):
    the caller goes on as without this fit. `site` names the caller for EVENTS (None: not counted there)."""
    M = np.asarray(M)                               # (its dtype kept: lstsq's answer bit for bit as before)
    try:
        a = np.linalg.lstsq(M, rhs, rcond=None)[0]
        if holds(M, rhs, a):
            return a, "lstsq"
    except _LAPACK_ERRORS:     # lapack_lite's dgelsd: DLASCL, "SVD did not converge"
        pass
    try:
        qr = _full_rank_qr(M)
        if qr is not None:
            a = np.linalg.solve(qr[1], qr[0].T @ rhs)
            if holds(M, rhs, a):
                _note(site, "qr")
                return a, "qr"
    except _LAPACK_ERRORS:
        pass
    _note(site, "unfit")
    return None, None


def _pinv_holds(A, P):
    if not np.isfinite(P).all():
        return False
    na = np.linalg.norm(A)
    return np.abs(A @ P @ A - A).max(initial=0.0) <= SOLVE_TOL * na * (1.0 + na * np.linalg.norm(P)) + 1e-300


def pinv(A, site=None):
    """The pseudo-inverse of A, checked (finite, A P A = A). Returns (P, how): how "pinv" - numpy's, as it always was;
    "qr" - numpy's failed, A has full column rank and P = R^-1 Q^T; (None, None) - none."""
    A = np.asarray(A)
    try:
        P = np.linalg.pinv(A)
        if _pinv_holds(A, P):
            return P, "pinv"
    except _LAPACK_ERRORS:
        pass
    try:
        qr = _full_rank_qr(A)
        if qr is not None:
            P = np.linalg.solve(qr[1], qr[0].T)
            if _pinv_holds(A, P):
                _note(site, "qr")
                return P, "qr"
    except _LAPACK_ERRORS:
        pass
    _note(site, "unfit")
    return None, None


def _svd_holds(A, u, s, vt):
    """Per matrix of the stack: finite, U's columns orthonormal, U S V^T = A within SOLVE_TOL of |A|."""
    fin = np.isfinite(u).all(axis=(-2, -1)) & np.isfinite(s).all(axis=-1) & np.isfinite(vt).all(axis=(-2, -1))
    with np.errstate(all="ignore"):
        back = np.einsum("...ik,...k,...kj->...ij", u, s, vt)
        na = np.linalg.norm(A, axis=(-2, -1))
        rec = np.abs(back - A).max(axis=(-2, -1), initial=0.0) <= SOLVE_TOL * na + 1e-300
        eye = np.eye(u.shape[-1])
        orth = np.abs(np.swapaxes(u, -1, -2) @ u - eye).max(axis=(-2, -1), initial=0.0) <= SOLVE_TOL
    return fin & rec & orth


def _svd_by_gram(A):
    """The thin SVD of one matrix (m >= n) through eigh of A^T A; U's columns of the zero singular values completed by
    QR. None when eigh fails."""
    m, n = A.shape
    try:
        w, V = np.linalg.eigh(A.T @ A)
    except _LAPACK_ERRORS:
        return None
    order = np.argsort(w)[::-1]
    w, V = w[order], V[:, order]
    s = np.sqrt(np.maximum(w, 0.0))
    good = s > np.finfo(float).eps * max(m, n) * max(s.max(initial=0.0), 1e-300)
    u = np.zeros((m, n))
    u[:, good] = (A @ V[:, good]) / s[good]
    s = np.where(good, s, 0.0)
    k = int(good.sum())
    if k < n:
        Q, _R = np.linalg.qr(np.column_stack([u[:, :k], np.eye(m)]))
        u[:, k:] = Q[:, k:n]
    return u, s, V.T


def svd(A, site=None):
    """The thin SVD (full_matrices=False) of a stack of matrices (..., m, n), m >= n, checked per matrix. Returns
    (u, s, vt, ok): numpy's own where it holds (all of them: as it always was); a matrix numpy failed on through eigh
    of A^T A; `ok` False where neither holds - its u, s, vt are zero and the caller goes on as without it."""
    A = np.asarray(A)
    try:
        u, s, vt = np.linalg.svd(A, full_matrices=False)
        ok = _svd_holds(A, u, s, vt)
    except _LAPACK_ERRORS:     # one matrix failed: the whole stack raised
        u = np.zeros(A.shape[:-1] + (A.shape[-1],))
        s = np.zeros(A.shape[:-2] + (A.shape[-1],))
        vt = np.zeros(A.shape[:-2] + (A.shape[-1], A.shape[-1]))
        ok = np.zeros(A.shape[:-2], bool)
    if ok.all():
        return u, s, vt, ok
    u, s, vt, ok = u.copy(), s.copy(), vt.copy(), np.array(ok, bool)
    bad = [()] if ok.ndim == 0 else list(zip(*np.nonzero(~ok), strict=True))
    for i in bad:
        got, how = None, "unfit"
        try:
            one = np.linalg.svd(A[i], full_matrices=False)
            if _svd_holds(A[i], *one):
                got, how = one, None
        except _LAPACK_ERRORS:
            pass
        if got is None:
            one = _svd_by_gram(A[i])
            if one is not None and _svd_holds(A[i], *one):
                got, how = one, "eigh"
        if how is not None:
            _note(site, how)
        if got is None:
            u[i], s[i], vt[i] = 0.0, 0.0, 0.0
        else:
            u[i], s[i], vt[i] = got
            ok[i] = True
    return u, s, vt, ok
