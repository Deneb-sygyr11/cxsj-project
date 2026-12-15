"""Self-signed ECDSA P-256 test certificate generation with the pinned OpenSSL.

The TLS benchmark uses one fixed certificate configuration across all groups:
ECDSA P-256 key, SHA-256 signature, self-signed, no client authentication.
Certificates are test-only and are stored under the run directory ``certs/``
(or a temporary discovery directory); their SHA-256 fingerprint is recorded in
``metadata.json``.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Optional

from .config import ConfigContext
from .errors import ExitCode, PqbenchError
from .util import atomic_write_json, iso_utc, run_capture, sha256_file

CERT_SUBJECT = "/CN=pqbench-benchmark/O=pqbench"
CERT_DAYS = 30
CERT_CURVE = "P-256"
CERT_SIGALG = "ecdsa_secp256r1_sha256"


def _openssl_env(ctx: ConfigContext) -> dict[str, str]:
    env = ctx.child_env()
    return env


def _pinned_openssl(ctx: ConfigContext) -> Path:
    openssl_bin = ctx.path("openssl_bin")
    if not openssl_bin.is_file():
        raise PqbenchError(
            f"pinned OpenSSL binary not found: {openssl_bin}",
            ExitCode.ENV,
            hint="check config/toolchains.yaml openssl.bin_dir or PQ_BENCH_OPENSSL_PREFIX",
        )
    return openssl_bin


def _run(ctx: ConfigContext, args: list[str], *, timeout: float = 60.0, what: str = "openssl") -> dict:
    cmd = [str(_pinned_openssl(ctx))] + args
    res = run_capture(cmd, env=_openssl_env(ctx), timeout=timeout)
    if res["exit_code"] != 0:
        raise PqbenchError(
            f"{what} failed (exit {res['exit_code']})",
            ExitCode.ENV,
            detail=(res.get("stderr") or res.get("stdout") or res.get("error") or "").strip(),
            hint="verify the pinned OpenSSL toolchain (scripts/build_toolchain.sh --check)",
        )
    return res


def generate_certs(
    ctx: ConfigContext,
    cert_dir: os.PathLike | str,
    *,
    run_dir: Optional[os.PathLike | str] = None,
) -> dict:
    """Generate a fresh self-signed ECDSA P-256 cert/key pair and verify it.

    Writes ``cert.pem`` (0644) and ``key.pem`` (0600) into ``cert_dir``.
    Returns metadata including the SHA-256 fingerprint and pinned OpenSSL
    version; raises :class:`PqbenchError` exit 3 on toolchain failure.
    """
    cert_dir = Path(cert_dir)
    cert_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(cert_dir, 0o700)
    except OSError:
        pass
    cert_path = cert_dir / "cert.pem"
    key_path = cert_dir / "key.pem"

    req_args = [
        "req",
        "-x509",
        "-newkey",
        "ec",
        "-pkeyopt",
        "ec_paramgen_curve:P-256",
        "-pkeyopt",
        "ec_param_enc:named_curve",
        "-nodes",
        "-keyout",
        str(key_path),
        "-out",
        str(cert_path),
        "-days",
        str(CERT_DAYS),
        "-subj",
        CERT_SUBJECT,
        "-sha256",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,digitalSignature,keyCertSign",
        "-addext",
        "extendedKeyUsage=serverAuth",
        "-addext",
        "subjectAltName=DNS:pqbench-benchmark,DNS:localhost,IP:127.0.0.1",
    ]
    req = _run(ctx, req_args, what="certificate generation")
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    if not cert_path.is_file() or not key_path.is_file():
        raise PqbenchError("certificate generation produced no output files", ExitCode.ENV)

    # ---- inspect / verify ---------------------------------------------------
    info = _run(ctx, ["x509", "-in", str(cert_path), "-noout", "-fingerprint", "-sha256"], what="cert fingerprint")
    fp_line = (info.get("stdout") or "").strip()
    m = re.search(r"Fingerprint=([0-9A-Fa-f:]+)", fp_line)
    if not m:
        raise PqbenchError("could not parse certificate SHA-256 fingerprint", ExitCode.ENV, detail=fp_line)
    fingerprint_colon = m.group(1).upper()
    fingerprint = fingerprint_colon.replace(":", "").lower()

    meta = _run(
        ctx,
        [
            "x509",
            "-in",
            str(cert_path),
            "-noout",
            "-subject",
            "-issuer",
            "-serial",
            "-dates",
            "-text",
        ],
        what="certificate metadata",
    )
    text = meta.get("stdout") or ""
    subject = _extract_line(text, r"^subject=(.+)$")
    issuer = _extract_line(text, r"^issuer=(.+)$")
    serial = _extract_line(text, r"^serial=(.+)$")
    not_before = _extract_line(text, r"^notBefore=(.+)$")
    not_after = _extract_line(text, r"^notAfter=(.+)$")
    sig_alg = _extract_line(text, r"^\s*Signature Algorithm:\s*(.+)$")
    pub_alg = _extract_line(text, r"^\s*Public Key Algorithm:\s*(.+)$")
    curve_oid = _extract_line(text, r"^\s*ASN1 OID:\s*(.+)$")
    nist_curve = _extract_line(text, r"^\s*NIST CURVE:\s*(.+)$")
    ca_true = "CA:TRUE" in text

    problems: list[str] = []
    if sig_alg and "ecdsa-with-SHA256" not in sig_alg:
        problems.append(f"signature algorithm is {sig_alg!r}, expected ecdsa-with-SHA256")
    if pub_alg and "id-ecPublicKey" not in pub_alg:
        problems.append(f"public key algorithm is {pub_alg!r}, expected id-ecPublicKey")
    if not ((curve_oid and "prime256v1" in curve_oid) or (nist_curve and "P-256" in nist_curve)):
        problems.append(f"certificate curve is not P-256 (OID={curve_oid!r}, NIST={nist_curve!r})")
    if subject and "pqbench-benchmark" not in subject:
        problems.append(f"unexpected subject {subject!r}")
    if subject and issuer and subject != issuer:
        problems.append("certificate is not self-signed (subject != issuer)")
    verify = run_capture(
        [str(_pinned_openssl(ctx)), "verify", "-CAfile", str(cert_path), str(cert_path)],
        env=_openssl_env(ctx),
        timeout=30,
    )
    verify_out = ((verify.get("stdout") or "") + (verify.get("stderr") or "")).strip()
    verify_ok = verify["exit_code"] == 0 and "OK" in verify_out
    if not verify_ok:
        problems.append(f"openssl verify failed: {verify_out}")
    if problems:
        raise PqbenchError(
            "generated certificate does not match the fixed benchmark certificate configuration",
            ExitCode.ENV,
            detail="\n".join(f"- {p}" for p in problems),
        )

    # ---- pinned OpenSSL version for provenance ------------------------------
    ver = run_capture([str(_pinned_openssl(ctx)), "version"], env=_openssl_env(ctx), timeout=15)
    openssl_version = (ver.get("stdout") or "").strip()

    rel_base = Path(run_dir) if run_dir is not None else cert_dir
    try:
        cert_rel = cert_path.resolve().relative_to(rel_base.resolve()).as_posix()
        key_rel = key_path.resolve().relative_to(rel_base.resolve()).as_posix()
    except (ValueError, OSError):
        cert_rel = str(cert_path)
        key_rel = str(key_path)

    result: dict[str, Any] = {
        "cert_path": cert_rel,
        "key_path": key_rel,
        "fingerprint_sha256": fingerprint,
        "fingerprint_sha256_colon": fingerprint_colon,
        "cert_pem_sha256": sha256_file(cert_path),
        "key_pem_sha256": sha256_file(key_path),
        "subject": subject,
        "issuer": issuer,
        "serial": serial,
        "not_before": not_before,
        "not_after": not_after,
        "key_algorithm": "EC P-256 (prime256v1)",
        "key_curve": "P-256",
        "signature_algorithm": sig_alg or "ecdsa-with-SHA256",
        "signature_algorithm_id": CERT_SIGALG,
        "self_signed": True,
        "ca_true": ca_true,
        "verify_ok": verify_ok,
        "verify_output": verify_out,
        "days_valid": CERT_DAYS,
        "subject_config": CERT_SUBJECT,
        "openssl_version": openssl_version,
        "generated_at_utc": iso_utc(),
        "test_only": True,
        "note": "self-signed ECDSA P-256 test certificate; private key is test-only and not a secret",
        "command": req.get("command"),
    }
    # Store a small sidecar next to the certs as well (convenient for offline review).
    try:
        atomic_write_json(cert_dir / "cert.meta.json", result)
    except OSError:
        pass
    return result


def _extract_line(text: str, pattern: str) -> Optional[str]:
    m = re.search(pattern, text, re.MULTILINE)
    return m.group(1).strip() if m else None
