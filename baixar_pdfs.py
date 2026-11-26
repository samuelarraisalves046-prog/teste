#!/usr/bin/env python3
"""
Baixa do Zenodo o PDF de cada artigo e salva em pdfs/<slug>.pdf.

Assim o PDF passa a ficar no próprio site, na mesma pasta da página do artigo,
como o Google Acadêmico exige. Só baixa o que ainda não existe na pasta pdfs/.

Uso:  python3 baixar_pdfs.py
(Roda automaticamente no GitHub pela ação "Baixar PDFs do Zenodo".)
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import build

UA = {"User-Agent": "RevistaMultiAcademica-migracao/1.0 (+https://www.revistamultiacademica.com.br)"}


def pegar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tentativas - 1:
                raise
            print(f"   nova tentativa ({e})")
            time.sleep(5 * (i + 1))


def main():
    xmls = sorted(list(build.CONTEUDO.glob("*.xml")) + list(build.CONTEUDO.glob("*.atom")))
    if not xmls:
        sys.exit("Coloque o backup .xml do Blogger na pasta conteudo/ primeiro.")
    build.montar_secoes()
    itens = [i for x in xmls for i in build.ler_backup(x) if i["tipo"] == "POST"]
    build.PDFS.mkdir(exist_ok=True)
    ok = falhas = pulados = 0
    for item in itens:
        a = build.processar_artigo(item)
        destino = build.PDFS / f"{a.slug}.pdf"
        if destino.exists():
            pulados += 1
            continue
        if not a.zenodo:
            print(f"- {a.slug}: sem link do Zenodo no post")
            falhas += 1
            continue
        try:
            reg = json.loads(pegar(f"https://zenodo.org/api/records/{a.zenodo}"))
            arquivos = [f for f in reg.get("files", []) if f.get("key", "").lower().endswith(".pdf")]
            if not arquivos:
                print(f"- {a.slug}: registro {a.zenodo} não tem PDF")
                falhas += 1
                continue
            link = arquivos[0]["links"].get("self") or arquivos[0]["links"].get("download")
            dados = pegar(link)
            if not dados.startswith(b"%PDF"):
                print(f"- {a.slug}: o arquivo baixado não é um PDF")
                falhas += 1
                continue
            destino.write_bytes(dados)
            ok += 1
            print(f"+ {a.slug} ({len(dados) // 1024} KB)")
        except Exception as e:  # noqa: BLE001
            print(f"- {a.slug}: erro {e}")
            falhas += 1
        time.sleep(1.5)  # respeita o limite de acessos do Zenodo
    print(f"\nBaixados: {ok} | Já existiam: {pulados} | Problemas: {falhas}")


if __name__ == "__main__":
    main()
