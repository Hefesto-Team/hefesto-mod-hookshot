from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


def manifesto_do_hefesto() -> Any:
    from hefesto_dualsense4unix.mods import manifesto as do_hefesto

    bruto = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
    try:
        return do_hefesto.ler_manifesto(RAIZ)
    except do_hefesto.ManifestoRecusadoError as exc:
        recusa = str(exc)
    campos = do_hefesto.Manifesto.model_fields
    if "desfazer" in campos:
        minima = str(bruto["hefesto"])
        assert recusa == do_hefesto.frase_do_hefesto("Hookshot", minima), recusa
        assert not do_hefesto.hefesto_aceita(minima), "recusou pela versão que não é a dele"
        return do_hefesto.Manifesto.model_validate(bruto)
    assert "desfazer" in recusa or "hefesto" in recusa, recusa
    assert bruto.pop("desfazer") == ["bash", "uninstall.sh", "--yes"], "o Remover desfaz o preparo"
    if "hefesto" not in campos:
        bruto.pop("hefesto")
    return do_hefesto.Manifesto.model_validate(bruto)


@pytest.fixture()
def lar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    casa = tmp_path / "casa"
    casa.mkdir()
    monkeypatch.setenv("HOME", str(casa))
    for nome in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        monkeypatch.delenv(nome, raising=False)
    return casa


def jogo_compilado(pasta: Path, *, com_lancador: bool = True) -> Path:
    (pasta / "bin").mkdir(parents=True, exist_ok=True)
    binario = pasta / "bin" / "hookshot"
    binario.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    binario.chmod(0o755)
    if com_lancador:
        lancador = pasta / "hookshot"
        lancador.write_text("#!/bin/sh\nexec \"$(dirname \"$0\")/bin/hookshot\" \"$@\"\n",
                            encoding="utf-8")
        lancador.chmod(0o755)
    return pasta
