from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import tempfile
from pathlib import Path

from porta_de_mentira import PortaDeMentira, ate

RAIZ = Path(__file__).resolve().parents[1]


def _nascer(tmp_path: Path, sinal_no_primeiro_pedido: bool) -> tuple[PortaDeMentira, int, str]:
    executar = json.loads((RAIZ / "hefesto-mod.json").read_text(encoding="utf-8"))["processo"][
        "executar"]
    achado = shutil.which(executar[0])
    assert achado, f"falta o {executar[0]} no PATH"
    comando = [achado, *(str(RAIZ / a) if (RAIZ / a).is_file() else a for a in executar[1:])]
    porta = PortaDeMentira()
    pasta = Path(tempfile.mkdtemp(prefix="hk"))
    caminho = pasta / "p.sock"
    dados = tmp_path / "dados"
    dados.mkdir()
    ambiente = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(tmp_path),
        "HEFESTO_MOD_SOCKET": str(caminho),
        "HEFESTO_MOD_FICHA": "ficha",
        "HEFESTO_MOD_DADOS": str(dados),
    }

    async def tudo() -> tuple[int, bytes]:
        aberto = await asyncio.start_unix_server(porta.atender, path=str(caminho))
        processo = await asyncio.create_subprocess_exec(
            *comando, cwd=tmp_path, env=ambiente,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)

        def parar_no_primeiro(metodo: str) -> None:
            if metodo == "mod.ola" and processo.returncode is None:
                processo.send_signal(signal.SIGTERM)

        if sinal_no_primeiro_pedido:
            porta.antes_de_responder = parar_no_primeiro
        try:
            if not sinal_no_primeiro_pedido:
                await ate(lambda: bool(porta.de("acessorios.estado"))
                          or processo.returncode is not None, prazo=10.0)
        finally:
            if processo.returncode is None and not sinal_no_primeiro_pedido:
                processo.send_signal(signal.SIGTERM)
            saida, _ = await asyncio.wait_for(processo.communicate(), 10.0)
            aberto.close()
        return (processo.returncode if processo.returncode is not None else 0), saida

    try:
        codigo, saida = asyncio.run(tudo())
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    return porta, codigo, saida.decode(errors="replace")


def test_o_processo_do_manifesto_nasce_fora_da_pasta_e_fala_com_o_hefesto(tmp_path: Path) -> None:
    porta, codigo, saida = _nascer(tmp_path, sinal_no_primeiro_pedido=False)
    assert porta.de("mod.ola"), saida
    assert porta.de("acessorios.estado"), saida
    assert codigo == 0, saida


def test_o_sinal_que_chega_com_a_extensao_nascendo_espera_ela_nascer_e_sai_zero(
        tmp_path: Path) -> None:
    porta, codigo, saida = _nascer(tmp_path, sinal_no_primeiro_pedido=True)
    assert codigo == 0, f"o processo morreu pelo sinal (código {codigo}) antes de acabar de nascer:\n{saida}"
    assert porta.pedidos[0][0] == "mod.ola"
    assert porta.de("controles.lista") and porta.de("acessorios.estado"), saida
