"""A extensão que falha num clique não fica surda com a luz presa.

Medido em 19/11/2026, com a porta de mentira e a pasta de dados sem escrita durante um clique na
Luz: o processo seguia vivo, o ``em_cena`` não mudava no ``perfil.trocou`` seguinte, nenhum pedido
saía depois da falha e o «Jogar» parava de responder. O ``ouvir_a_porta`` não tinha ``try/finally``
e ``rodar`` só esperava o ``fim``: a tarefa morta ficava na lista, sem aviso no diário, e com o
jogo em cena a luz e o gatilho firme ficavam no controle ao sair do jogo.

Agora a gravação que falha vira uma linha no diário e o clique não vale (a janela volta ao que
está gravado); o laço que cai arma o fim com saída diferente de zero e deixa o traceback no diário,
e o processo sai para o Hefesto o relançar.

Decisão D-2511-A-EXTENSAO-QUE-CAI-SAI-COM-FALHA-E-O-HEFESTO-A-RELANCA: saída 1 com o traceback no
diário; a porta que fechou encerra em silêncio.
"""
from __future__ import annotations

import asyncio
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

import pytest
from porta_de_mentira import AZUL, MESA_MISTA, PortaDeMentira, ate, rodar_com_a_porta

import janela
import servidor

NA_CENA: dict[str, Any] = {"perfil": "Hookshot", "jogo": None, "controles": [
    {"jogador": n, "perfil": "Hookshot", "jogo": None} for n in (1, 2, 3, 4)]}
FORA_DE_CENA: dict[str, Any] = {"perfil": "Padrão", "jogo": None, "controles": []}
ALVO = janela.ident(AZUL)


def _clicar(luz: str) -> dict[str, Any]:
    return {"mod": "hookshot", "acao": "luz", "alvo": ALVO, "valor": luz}  # (noqa-acento): chave do contrato


def test_a_gravacao_que_falha_nao_tira_a_luz_do_perfil_seguinte(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    dados = tmp_path / "dados"
    dados.mkdir()

    async def corpo(porta: PortaDeMentira, _ext: Any) -> None:
        await ate(lambda: bool(porta.de("acessorios.estado")))
        await porta.evento("extensao.acao", _clicar("zora"))
        await ate(lambda: (dados / servidor.ESCOLHAS).exists())
        await porta.evento("perfil.trocou", NA_CENA)
        await ate(lambda: bool(porta.de("luz.set")))
        shutil.rmtree(dados)
        antes = len(porta.de("acessorios.estado"))
        await porta.evento("extensao.acao", _clicar("goron"))
        await ate(lambda: len(porta.de("acessorios.estado")) > antes)
        await porta.evento("perfil.trocou", FORA_DE_CENA)
        await ate(lambda: any(p["rgb"] == [0, 0, 0] for p in porta.de("luz.set")))

    porta = rodar_com_a_porta(tmp_path, monkeypatch, corpo, dados=dados)
    azul = next(a for a in porta.ultimo_estado()["aparelhos"] if a["nome"] == "Starlight Blue")
    assert {c["id"]: c["valor"] for c in azul["controles"]}["luz"] == "zora", \
        "o clique que não gravou não vale"
    assert "não gravou" in capsys.readouterr().err, "a falha vai ao diário"


def test_o_jogar_responde_depois_da_gravacao_que_falhou(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dados = tmp_path / "dados"
    dados.mkdir()

    async def corpo(porta: PortaDeMentira, _ext: Any) -> None:
        await ate(lambda: bool(porta.de("lancador.jogos")))
        shutil.rmtree(dados)
        await porta.evento("extensao.acao", _clicar("zora"))
        await ate(lambda: len(porta.de("acessorios.estado")) >= 2)
        await porta.evento("extensao.acao", {"mod": "hookshot", "acao": janela.ACAO_DE_JOGAR})  # (noqa-acento): chave do contrato
        await ate(lambda: bool(porta.de("lancador.abrir")))

    rodar_com_a_porta(tmp_path, monkeypatch, corpo, dados=dados)


def _sair_com(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
              derrubar: Any) -> tuple[int | None, float]:
    """Roda ``servidor.rodar`` contra a porta de mentira, manda o evento que ``derrubar`` faz
    levantar e devolve o código de saída e o tempo até ele (``None``: o processo seguiu vivo)."""
    porta = PortaDeMentira(MESA_MISTA)
    pasta = Path(tempfile.mkdtemp(prefix="hk"))
    caminho = pasta / "p.sock"
    monkeypatch.setenv("HEFESTO_MOD_SOCKET", str(caminho))
    monkeypatch.setenv("HEFESTO_MOD_FICHA", "ficha")
    monkeypatch.delenv("HEFESTO_MOD_DADOS", raising=False)
    monkeypatch.setattr(servidor.Extensao, "ao_evento", derrubar)

    async def tudo() -> tuple[int | None, float]:
        aberto = await asyncio.start_unix_server(porta.atender, path=str(caminho))
        tarefa = asyncio.create_task(servidor.rodar())
        try:
            await ate(lambda: bool(porta.de("lancador.jogos")))
            await asyncio.sleep(0.1)
            inicio = time.monotonic()
            await porta.evento("perfil.trocou", NA_CENA)
            try:
                codigo = await asyncio.wait_for(asyncio.shield(tarefa), 2.0)
            except asyncio.TimeoutError:
                return None, time.monotonic() - inicio
            return codigo, time.monotonic() - inicio
        finally:
            tarefa.cancel()
            await asyncio.gather(tarefa, return_exceptions=True)
            aberto.close()

    try:
        return asyncio.run(tudo())
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def test_a_excecao_no_ao_evento_encerra_o_processo_com_codigo_de_falha(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    async def derrubar(_self: Any, mensagem: dict[str, Any]) -> bool:
        if mensagem.get("method") == "porta.fechou":
            return False
        raise KeyError("falha forçada")

    codigo, demorou = _sair_com(tmp_path, monkeypatch, derrubar)
    assert codigo is not None and codigo != 0, "o processo sai com falha"
    assert demorou < 2.0
    assert "falha forçada" in capsys.readouterr().err, "o traceback vai ao diário"
