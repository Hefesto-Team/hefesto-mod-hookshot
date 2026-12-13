from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import RAIZ, jogo_compilado, manifesto_do_hefesto

pytest.importorskip("hefesto_dualsense4unix")

MANIFESTO = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))
PERFIL = json.loads((RAIZ / "perfis" / "hookshot.json").read_text(encoding="utf-8"))


def test_o_hefesto_aceita_o_manifesto(monkeypatch: pytest.MonkeyPatch) -> None:
    from hefesto_dualsense4unix.mods import manifesto as do_hefesto

    lido = manifesto_do_hefesto()
    assert lido.id == "hookshot"
    assert lido.api_aceita()
    if "desfazer" not in do_hefesto.Manifesto.model_fields:
        return
    monkeypatch.setattr(do_hefesto, "versao_do_hefesto", lambda: MANIFESTO["hefesto"])
    assert do_hefesto.ler_manifesto(RAIZ).desfazer == MANIFESTO["desfazer"]
    monkeypatch.setattr(do_hefesto, "versao_do_hefesto", lambda: "0.9.5.4")
    with pytest.raises(do_hefesto.ManifestoRecusadoError, match="pede o Hefesto"):
        do_hefesto.ler_manifesto(RAIZ)


def test_o_hefesto_aceita_o_perfil_e_o_nome_vira_o_arquivo() -> None:
    from hefesto_dualsense4unix.profiles.schema import Profile
    from hefesto_dualsense4unix.profiles.slug import slugify

    perfil = Profile.model_validate(PERFIL)
    assert slugify(perfil.name) == "hookshot"


def test_o_hefesto_le_o_jogo_pelo_leitor_do_manifesto(lar: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    from hefesto_dualsense4unix.integrations.censo_dos_lancadores import (
        lancador_da_modificacao,
        ler_por_processo,
    )

    pasta = jogo_compilado(lar / "Games" / "Hookshot")
    lancador = lancador_da_modificacao("hookshot", MANIFESTO["lancador"], RAIZ)
    assert lancador.leitor is not None
    biblioteca = ler_por_processo(lancador.leitor, bwrap=False)
    jogos = list(getattr(biblioteca, "jogos", []))
    assert len(jogos) == 1
    assert getattr(jogos[0], "caminho", None) == pasta
    assert getattr(jogos[0], "janela", "") == "hookshot"
