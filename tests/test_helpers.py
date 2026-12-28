"""Helper programs without compiling (to-do 48): ready-made downloads, free-space checks, the package helper."""
import hashlib
import io
import json
import os
import subprocess
import tarfile
from collections import namedtuple
from pathlib import Path

import pytest

from hamlet import helpers as H
from hamlet import pkghelper as P

OS13 = 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\nVERSION_ID="13"\n'
PIOS = 'ID=raspbian\nID_LIKE=debian\nVERSION_ID="13"\n'  # older Pi OS images say raspbian
UBUNTU = 'ID=ubuntu\nID_LIKE=debian\nVERSION_ID="24.04"\n'


@pytest.mark.parametrize("text,machine,tag", [
    (OS13, "aarch64", "debian13-arm64"), (PIOS, "aarch64", "debian13-arm64"), (OS13, "x86_64", "debian13-amd64"),
    (OS13, "armv7l", None), (UBUNTU, "aarch64", None), ('ID=debian\nVERSION_ID="12"\n', "aarch64", "debian12-arm64"),
])
def test_platform_tag(tmp_path, text, machine, tag):
    f = tmp_path / "os-release"
    f.write_text(text)
    assert H.platform_tag(f, machine) == tag


def test_catalog_has_jf8call_and_xara_for_a_pi_and_nothing_else():
    assert H.prebuilt("jf8call", "debian13-arm64").runtime == H.JF8CALL_RUNTIME
    assert H.prebuilt("xara", "debian13-arm64").member == "xara/xara"
    assert H.prebuilt("jf8call", "debian12-arm64") is None and H.prebuilt("jf8call", None) is None
    for ps in H.CATALOG.values():
        for p in ps:
            assert len(p.sha256) == 64 and p.url.startswith("https://github.com/2richjohnson/hamlet/releases/")


def _archive(member: str, body: bytes) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        ti = tarfile.TarInfo(member)
        ti.size, ti.mode = len(body), 0o755
        tf.addfile(ti, io.BytesIO(body))
    return buf.getvalue()


def _fake(blob: bytes, member="jf8call/jf8call", name="jf8call"):
    p = H.Prebuilt(name, "9.9", "debian13-arm64", "x.tar.gz", hashlib.sha256(blob).hexdigest(), len(blob), member,
                   ("libfoo1",))
    return p, (lambda url: io.BytesIO(blob))


R = namedtuple("R", "returncode stdout stderr")


def _no_tools(cmd, **kw):  # ldd finds everything, dpkg says libfoo1 is installed
    return R(0, "install ok installed" if cmd[0] == "dpkg-query" else "", "")


def test_download_checks_the_sha256_and_puts_the_program_in_place(tmp_path):
    blob = _archive("jf8call/jf8call", b"#!/bin/sh\necho jf8call\n")
    p, fetch = _fake(blob)
    dest = tmp_path / "bin" / "jf8call"
    got = H.install_prebuilt(p, tmp_path / "data", dest=dest, fetch=fetch, log=lambda s: None, run=_no_tools)
    assert got == str(dest) and dest.read_bytes() == b"#!/bin/sh\necho jf8call\n" and os.access(dest, os.X_OK)
    st = H.progress(tmp_path / "data", "jf8call")
    assert st["state"] == "done" and st["missing"] == []
    assert not list((tmp_path / "data" / "build").glob("*.part"))


def test_a_tampered_download_installs_nothing(tmp_path):
    blob = _archive("jf8call/jf8call", b"good")
    p, _ = _fake(blob)
    dest = tmp_path / "bin" / "jf8call"
    with pytest.raises(H.HelperError, match="SHA-256"):
        H.install_prebuilt(p, tmp_path, dest=dest, fetch=lambda url: io.BytesIO(blob[:-3] + b"bad"),
                           log=lambda s: None, run=_no_tools)
    assert not dest.exists() and H.progress(tmp_path, "jf8call")["state"] == "failed"


def test_missing_runtime_packages_are_reported_after_the_download(tmp_path):
    blob = _archive("jf8call/jf8call", b"x")
    p, fetch = _fake(blob)

    def run(cmd, **kw):
        return R(1, "", "no packages found") if cmd[0] == "dpkg-query" else R(0, "", "")
    H.install_prebuilt(p, tmp_path, dest=tmp_path / "jf8call", fetch=fetch, log=lambda s: None, run=run)
    st = H.progress(tmp_path, "jf8call")
    if os.path.exists("/usr/bin/dpkg-query"):
        assert st["missing"] == ["libfoo1"] and "libfoo1" in st["step"]


def test_not_enough_space_says_so_before_downloading(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "free_mb", lambda path: 40)
    blob = _archive("jf8call/jf8call", b"x")
    p, _ = _fake(blob)
    called = []
    with pytest.raises(H.HelperError, match="Not enough free space.*32 GB"):
        H.install_prebuilt(p, tmp_path, dest=tmp_path / "jf8call", fetch=lambda u: called.append(u),
                           log=lambda s: None)
    assert called == []


def test_building_jf8call_checks_space_first(tmp_path, monkeypatch):
    from hamlet import jf8install as J
    monkeypatch.setattr(H, "free_mb", lambda path: 900)
    ran = []
    with pytest.raises(J.InstallError, match="about 1500 MB.*900 MB"):
        J.install(tmp_path, dest=tmp_path / "jf8call", run=lambda *a, **k: ran.append(a), log=lambda s: None)
    assert ran == [] and J.progress(tmp_path)["state"] == "failed"


# ------------------------------------------------------------------ the package helper
def _helper(tmp_path) -> Path:
    """The real helper script, with apt-get replaced by a recorder."""
    bin_ = tmp_path / "fakebin"
    bin_.mkdir()
    (bin_ / "apt-get").write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/apt.log\n')
    (bin_ / "apt-get").chmod(0o755)
    s = tmp_path / "hamlet-pkg"
    s.write_text(P.script_text().replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin", f"PATH={bin_}:/usr/bin:/bin"))
    s.chmod(0o755)
    return s


@pytest.mark.skipif(os.name == "nt", reason="the package helper is a Linux sudo script")
def test_helper_installs_only_its_fixed_bundles(tmp_path):
    s = _helper(tmp_path)
    run = lambda *a: subprocess.run([str(s), *a], capture_output=True, text=True)  # noqa: E731
    assert run("--check").stdout.strip() == f"hamlet-pkg {P.VERSION}"
    assert run("fldigi").returncode == 0
    log = (tmp_path / "apt.log").read_text().splitlines()
    assert log[0].startswith("update") and log[1] == "install -y -q fldigi xvfb"
    for bad in (["vim"], ["fldigi", "vim"], ["fldigi;id"], ["-o", "APT::x=y"], [""], []):
        r = run(*bad)
        assert r.returncode == 2, bad
    assert len((tmp_path / "apt.log").read_text().splitlines()) == 2  # nothing else reached apt


def test_every_bundle_is_in_the_script():
    t = P.script_text()
    for b, pkgs in P.BUNDLES.items():
        assert f'{b}) PKGS="{" ".join(pkgs)}"' in t
        assert all(c.isalnum() or c in "+-." for pk in pkgs for c in pk)  # plain package names only


def test_sudoers_line_allows_only_the_helper():
    t = P.sudoers_text("rich")
    assert t.strip().splitlines()[-1] == "rich ALL=(root) NOPASSWD: /usr/local/sbin/hamlet-pkg"
    for bad in ("root", "", "a b", "x,ALL", "r#c"):
        with pytest.raises(ValueError):
            P.sudoers_text(bad)


@pytest.mark.skipif(os.name == "nt", reason="the package helper is a Linux sudo script")
def test_setup_checks_sudoers_before_installing_and_stops_on_failure(monkeypatch):
    monkeypatch.setattr(P.sys, "platform", "linux")
    monkeypatch.setattr(P.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(P.shutil, "which", lambda x: "/usr/bin/sudo")
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return R(1 if "visudo" in cmd else 0, "", "")
    assert P.setup(run=run, out=lambda s: None, user="rich") == 1
    assert len(calls) == 1 and calls[0][1] == "visudo"  # nothing was installed


def test_available_needs_the_current_version(monkeypatch, tmp_path):
    monkeypatch.setattr(P.sys, "platform", "linux")
    monkeypatch.setattr(P.os.path, "isfile", lambda p: True)
    assert P.available(run=lambda *a, **k: R(0, f"hamlet-pkg {P.VERSION}\n", ""))["ok"]
    assert not P.available(run=lambda *a, **k: R(0, "hamlet-pkg 0\n", ""))["ok"]
    assert "password" in P.available(run=lambda *a, **k: R(1, "", "sudo: a password is required"))["why"]


def test_run_bundle_records_how_it_ended(tmp_path):
    assert P.run_bundle(tmp_path, "xara", run=lambda cmd, **kw: R(0, "", "")) == 0
    assert P.progress(tmp_path, "xara")["state"] == "done"

    def fail(cmd, stdout=None, **kw):
        stdout.write("E: Unable to locate package libasound2t64\n")
        return R(100, "", "")
    assert P.run_bundle(tmp_path, "xara", run=fail) == 100
    st = P.progress(tmp_path, "xara")
    assert st["state"] == "failed" and "Unable to locate" in st["step"]
    with pytest.raises(ValueError):
        P.run_bundle(tmp_path, "vim")


def test_published_archives_match_the_catalog():
    """The files in ~/hamlet-helpers (what gets uploaded) are the ones the catalog pins, when they're here."""
    d = Path.home() / "hamlet-helpers" / "helpers-1"
    if not d.is_dir():
        pytest.skip("release files not on this computer")
    for ps in H.CATALOG.values():
        for p in ps:
            f = d / p.file
            assert f.stat().st_size == p.size and hashlib.sha256(f.read_bytes()).hexdigest() == p.sha256
            with tarfile.open(f) as tf:
                assert tf.getmember(p.member).isfile()
                names = tf.getnames()
            assert any(n.endswith(("COPYING", "LICENSE")) for n in names) and any(n.endswith("SOURCE.txt") for n in names)
    assert json.dumps  # keep the import used


# ------------------------------------------------------------------ what the console is told
def _dpkg(installed):
    def run(cmd, **kw):
        if cmd[0] == "dpkg-query":
            return R(0, "install ok installed", "") if cmd[-1] in installed else R(1, "", "")
        return R(0, "", "")
    return run


def test_status_for_a_pi_offers_the_download_and_the_runtime_packages(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "find", lambda name, cfg=None: None)
    monkeypatch.setattr(H.shutil, "which", lambda x: "/usr/bin/" + x)
    st = H.status("jf8call", tmp_path, can=True, tag="debian13-arm64", run=_dpkg({"libportaudio2"}),
                  helper={"ok": True, "why": ""})
    assert st["how"] == "download" and st["bundle"] == "jf8call" and st["size_mb"] == 6.9
    assert "libportaudio2" not in st["missing"] and "libqt6core6t64" in st["missing"]
    assert st["sudo"].startswith("sudo apt install -y libqt6core6t64")
    assert "qt6-base-dev" not in st["sudo"]  # no build packages when there's a ready-made copy


def test_status_elsewhere_falls_back_to_building_and_xara_has_no_way(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "find", lambda name, cfg=None: None)
    monkeypatch.setattr(H.shutil, "which", lambda x: "/usr/bin/" + x)
    st = H.status("jf8call", tmp_path, can=True, tag=None, run=_dpkg(set()), helper={"ok": False, "why": "x"})
    assert st["how"] == "build" and st["bundle"] == "jf8call-build" and "qt6-base-dev" in st["missing"]
    assert H.status("xara", tmp_path, can=True, tag=None, run=_dpkg(set()), helper={})["how"] == "none"


def test_status_fldigi_is_its_packages(tmp_path, monkeypatch):
    monkeypatch.setattr(H.shutil, "which", lambda x: "/usr/bin/dpkg-query" if x == "dpkg-query" else None)
    st = H.status("fldigi", tmp_path, can=True, run=_dpkg(set()), helper={"ok": False, "why": "not set up"})
    assert st["how"] == "packages" and st["installed"] is None and st["missing"] == ["fldigi", "xvfb"]


def test_status_says_when_the_card_is_too_small(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "find", lambda name, cfg=None: None)
    monkeypatch.setattr(H, "free_mb", lambda p: 200)
    monkeypatch.setattr(H.shutil, "which", lambda x: "/usr/bin/" + x)
    st = H.status("jf8call", tmp_path, can=True, tag=None, run=_dpkg(set()), helper={})
    assert "1500 MB" in st["space"] and "200 MB" in st["space"]
    st = H.status("jf8call", tmp_path, can=True, tag="debian13-arm64", run=_dpkg(set()), helper={})
    assert st["space"] == ""  # the 7 MB download fits where the build doesn't
