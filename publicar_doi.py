#!/usr/bin/env python3
"""
Publica um artigo novo só com o DOI do Zenodo.

Busca no Zenodo: título, autores, data, resumo, abstract, palavras-chave e PDF.
Cria artigos-novos/<nome>.json (o mesmo formato do painel Pages CMS, então
dá para corrigir qualquer campo depois pelo painel) e salva o PDF em uploads/.

Uso:  python3 publicar_doi.py "10.5281/zenodo.123456" "Enfermagem" ["Enfermagem (UNIP)"]
(Roda pelo GitHub: aba Actions → "Publicar artigo pelo DOI" → Run workflow.)
"""
import json
import re
import sys
import time
import urllib.request

import build

UA = {"User-Agent": "RevistaMultiAcademica-publicador/1.0 (+https://www.revistamultiacademica.com.br)"}
SEM_AREA = "(nenhuma)"


def pegar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tentativas - 1:
                raise
            print(f"   nova tentativa ({e})")
            time.sleep(5 * (i + 1))


def id_zenodo(texto):
    for rx in build.ZENODO_RE:
        m = rx.search(texto or "")
        if m:
            return m.group(1)
    m = re.fullmatch(r"\s*(\d{4,})\s*", texto or "")
    return m.group(1) if m else ""


def separar_resumo(descricao_html):
    """Separa RESUMO / Palavras-chave / ABSTRACT / Keywords do texto do Zenodo."""
    t = build.texto_puro(descricao_html)
    abstract, keywords_en = "", []
    m = re.search(r"\bABSTRACT\b\s*[:.\-–]?\s*|\bAbstract\s*[:.\-–]\s*", t)
    if m:
        t, abstract = t[:m.start()].strip(), t[m.end():].strip()
    def tirar_palavras(txt, rotulo):
        mm = re.search(rotulo + r"\s*[:.\-–]\s*(.+)$", txt, re.I | re.S)
        if not mm:
            return txt.strip(), []
        palavras = [p.strip(" .") for p in re.split(r"[;,]|\.\s+", mm.group(1)) if p.strip(" .")]
        return txt[:mm.start()].strip(), palavras
    t, palavras = tirar_palavras(t, r"Palavras\s*[\-–—]?\s*chaves?")
    abstract, keywords_en = tirar_palavras(abstract, r"Key\s*[\-–—]?\s*words?")
    t = re.sub(r"^\s*RESUMO\s*[:.\-–]?\s*", "", t, flags=re.I)
    return t.strip(), palavras, abstract.strip(), keywords_en


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    doi_digitado = sys.argv[1].strip()
    areas = [a.strip() for a in sys.argv[2:] if a.strip() and a.strip() != SEM_AREA]
    rid = id_zenodo(doi_digitado)
    if not rid:
        sys.exit(f"ERRO: não reconheci um DOI/link do Zenodo em: {doi_digitado!r}\n"
                 "Use o formato 10.5281/zenodo.123456 ou o link https://zenodo.org/records/123456")

    print(f"Buscando registro {rid} no Zenodo…")
    reg = json.loads(pegar(f"https://zenodo.org/api/records/{rid}"))
    md = reg.get("metadata", {})
    titulo = re.sub(r"\s+", " ", md.get("title", "")).strip()
    if not titulo:
        sys.exit("ERRO: o registro do Zenodo não tem título.")
    autores = [build.nome_exibicao(c.get("name", "").strip()) for c in md.get("creators", []) if c.get("name")]
    resumo, palavras, abstract, keywords = separar_resumo(md.get("description", ""))
    zk = [p.strip(" .") for k in md.get("keywords", []) for p in re.split(r"\.\s+|;\s*", k) if p.strip(" .")]
    if zk and not palavras:
        palavras = zk
    doi = (md.get("doi") or reg.get("doi") or f"10.5281/zenodo.{rid}").strip()
    journal = md.get("journal") or {}

    # evita duplicar: se já existe artigo com esse DOI, atualiza o mesmo arquivo
    build.NOVOS.mkdir(exist_ok=True)
    destino = None
    for f in build.NOVOS.glob("*.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("doi", "").strip().lower() == doi.lower():
                destino = f
        except Exception:  # noqa: BLE001
            pass
    nome = destino.stem if destino else build.slugify(titulo)[:80].strip("-")
    destino = destino or build.NOVOS / f"{nome}.json"

    # PDF
    pdfs = [f for f in reg.get("files", []) if f.get("key", "").lower().endswith(".pdf")]
    caminho_pdf = ""
    if pdfs:
        link = pdfs[0]["links"].get("self") or pdfs[0]["links"].get("content") or pdfs[0]["links"].get("download")
        dados = pegar(link)
        if dados.startswith(b"%PDF"):
            build.UPLOADS.mkdir(exist_ok=True)
            (build.UPLOADS / f"{nome}.pdf").write_bytes(dados)
            caminho_pdf = f"/uploads/{nome}.pdf"
            tam = len(dados) / 1024 / 1024
            print(f"PDF salvo ({tam:.1f} MB)" + ("  ATENÇÃO: acima de 5 MB, o Google Acadêmico ignora!" if tam > 5 else ""))
    if not caminho_pdf:
        print("ATENÇÃO: o registro não tem PDF; o artigo será publicado só com o texto.")

    artigo = {
        "titulo": titulo,
        "autores": autores,
        "data": md.get("publication_date", ""),
        "areas": areas,
        "volume": int(journal["volume"]) if str(journal.get("volume", "")).isdigit() else None,
        "numero": str(journal.get("issue", "") or ""),
        "doi": doi,
        "zenodo": f"https://zenodo.org/records/{rid}",
        "pdf": caminho_pdf,
        "resumo": resumo,
        "palavras_chave": palavras,
        "abstract": abstract,
        "keywords": keywords,
        "texto": "",
    }
    destino.write_text(json.dumps(artigo, ensure_ascii=False, indent=2), encoding="utf-8")
    # acrescenta a linha do artigo novo no arquivo de estatísticas (números em zero)
    est = build.RAIZ / "estatisticas.csv"
    endereco = f"/{rid}/"
    if est.exists() and endereco not in est.read_text(encoding="utf-8-sig"):
        with est.open("a", encoding="utf-8", newline="") as f:
            titulo_curto = re.sub(r"[;\r\n]+", " ", titulo)[:90]
            f.write(f"{endereco};0;0;0;0;0;0;0;{titulo_curto}\n")
        print(f"  Linha adicionada em estatisticas.csv: {endereco}")
    print(f"\nArtigo criado: {destino.name}")
    print(f"  Título:  {titulo}")
    print(f"  Autores: {'; '.join(autores) or 'NENHUM (corrija no painel!)'}")
    print(f"  Data:    {artigo['data']}  |  Áreas: {', '.join(areas) or 'nenhuma'}")
    print(f"  Endereço: {build.SITE_URL}/{rid}/")


if __name__ == "__main__":
    main()
