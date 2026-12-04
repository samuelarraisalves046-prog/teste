#!/usr/bin/env python3
"""
Gerador do site da Revista MultiAcadêmica.

Lê o backup XML do Blogger (pasta conteudo/) e cria o site estático completo
na pasta public/, pronto para o Cloudflare Pages, seguindo as regras de
inclusão do Google Acadêmico:
  - cada artigo em uma URL própria (/artigos/<slug>/)
  - fichas citation_ gravadas no <head> do HTML (sem JavaScript)
  - PDF na mesma pasta da página do artigo
  - páginas de navegação por volume, área, instituição e data
  - redirecionamentos 301 dos endereços antigos do Blogger

Uso:  python3 build.py
Só usa a biblioteca padrão do Python (não precisa instalar nada).
"""
import html
import json
import os
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

# ---------------------------------------------------------------- CONFIGURAÇÃO
RAIZ = Path(__file__).resolve().parent
CONTEUDO = RAIZ / "conteudo"
PDFS = RAIZ / "pdfs"
STATIC = RAIZ / "static"
SAIDA = RAIZ / "public"

SITE_URL = os.environ.get("SITE_URL", "https://www.revistamultiacademica.com.br").rstrip("/")
REVISTA = "Revista MultiAcadêmica"
ISSN = "3086-2272"
SLOGAN = "Conhecimento sem fronteiras"
EDITORA = "Revista MultiAcadêmica"
IDIOMA = "pt"
ANO_BASE_VOLUME = 2022  # v. 1 = 2023, v. 2 = 2024 ...
POR_PAGINA = 6          # artigos por página nas listas
EMAIL = "revistamultiacademica@gmail.com"
LICENCA_NOME = "CC BY 4.0"
LICENCA_URL = "https://creativecommons.org/licenses/by/4.0/"
OAI_DOMINIO = "revistamultiacademica.com.br"
DOMINIOS_ANTIGOS = {"www.revistamultiacademica.com.br", "revistamultiacademica.com.br"}

VOLUMES = {"volume01": 1, "volume02": 2, "volume03": 3, "volume04": 4}

GRUPOS_AREAS = [
    ("Ciências da Saúde", [
        ("Biomedicina", "Biomedicina"), ("Enfermagem", "Enfermagem"), ("farmacia", "Farmácia"),
        ("Fisioterapia", "Fisioterapia"), ("Medicina Veterinaria", "Medicina Veterinária"),
        ("Odontologia", "Odontologia"), ("Psicologia", "Psicologia"), ("medicina", "Medicina")]),
    ("Ciências Jurídicas", [("Direito", "Direito")]),
    ("Humanas e Educação", [
        ("Geografia", "Geografia"), ("História", "História"), ("Jornalismo", "Jornalismo"),
        ("Letras", "Letras"), ("Pedagogia", "Pedagogia"), ("Física", "Física"), ("Quimica", "Química")]),
    ("Engenharia e Tecnologia", [
        ("Engenharia Civil", "Engenharia Civil"), ("Engenharia Eletrica", "Engenharia Elétrica"),
        ("Engenharia de producao", "Engenharia de Produção"),
        ("Engenharia de computacao", "Engenharia de Computação"),
        ("Ciencia da Computacao", "Ciência da Computação"), ("Sistema de Informacao", "Sistemas de Informação")]),
    ("Sociais Aplicadas", [
        ("Administração", "Administração"), ("Ciencias contábeis", "Ciências Contábeis"),
        ("Servico Social", "Serviço Social"), ("Arquitetura e Urbanismo", "Arquitetura e Urbanismo"),
        ("Economia", "Economia")]),
]

UNIGRANDE_GERAL = "unigrande"
UNIGRANDE_NOME = "UNIGRANDE - Grajaú-MA"
UNIGRANDE_GRUPOS = [
    ("Ciências da Saúde", [
        ("unigrandefarmacia", "Farmácia"), ("unigrandefisioterapia", "Fisioterapia"),
        ("unigrandeterapiaocupacional", "Terapia Ocupacional"), ("unigrandenutricao", "Nutrição"),
        ("unigrandebiomed", "Biomedicina")]),
    ("Humanas e Educação", [
        ("unigrandepedagogia", "Pedagogia"), ("unigrandeedufisica", "Educação Física"),
        ("unigrandejornalismo", "Jornalismo")]),
    ("Sociais Aplicadas", [
        ("unigrandeservsocial", "Serviço Social"), ("unigrandecontabeis", "Ciências Contábeis"),
        ("unigrandeadm", "Administração")]),
    ("Gestão", [
        ("unigrandegestaocomercial", "Gestão Comercial"), ("unigrandegestaofinanceira", "Gestão Financeira")]),
]
UNIGRANDE_MSG = ("Periódico oficial do <strong>Centro Universitário UniGrande</strong> em Grajaú/MA, "
                 "espaço institucional de divulgação científica destinado à publicação da produção acadêmica, "
                 "desenvolvido em parceria com a Revista MultiAcadêmica.")

UNIP_GERAL = "unipimperatriz"
UNIP_NOME = "UNIP - Imperatriz"
UNIP_CURSOS = [("unipenfermagem", "Enfermagem"), ("unipeducacaofisica", "Educação Física"),
               ("unipfisioterapia", "Fisioterapia")]
UNIP_MSG = ("Periódico oficial da <strong>UNIP - Universidade Paulista em Imperatriz/MA</strong>, "
            "espaço institucional de divulgação científica destinado à publicação da produção acadêmica, "
            "desenvolvido em parceria com a Revista MultiAcadêmica.")

# Artigos fixos da caixa "mais lidos" (o link antigo é convertido automaticamente)
MAIS_LIDOS = [
    ("/2025/12/diferencas-entre-lentes-de-resina-e-lente-de-ceramica-na-odontologia-estetica.html",
     "Diferença entre lentes de resina e lentes de cerâmica na odontologia estética: revisão integrativa de literatura",
     "Brenda Lorrana Pinheiro Santos Arrais et al.", "Odontologia"),
    ("/2025/11/-papel-do-assistente-social-no-acolhimento-institucional-infantil.html",
     "O papel do assistente social no acolhimento social: um estudo sobre a instituição Casa da Criança da cidade de Imperatriz-MA",
     "Sabrina Feitosa Bueno; Sara Kethelen Silva", "Serviço Social"),
    ("/intervencoes-fisioterapeuticas-no-pos-operatorio-de-artroplastia-de-quadril",
     "Intervenções fisioterapêuticas no pós-operatório de artroplastia de quadril: revisão integrativa",
     "Gerlane Almeida Faustino; Gustavo Nélio Brandão Penha; Heusly Reis Melo; Jorlane Araújo Lima; Lorena Barros de Melo",
     "Fisioterapia"),
    ("/20361213",
     "Brinquedoterapia: estratégia de humanização no cuidado à criança hospitalizada",
     "Ana Beatriz Silva Soares; Gelsigleide Fernandes Sena; Joelma da Silva Oliveira; Maria Betania Silva Soares; Neziane Alves Mendes Almeida; Pedro Henrique Rodrigues Alencar",
     "Enfermagem"),
]

MENU_FIXO = [  # (texto, caminho antigo) — convertido para o novo endereço
    ("Equipe Editorial", "/p/equipe-editorial.html"),
    ("Sobre a Revista", "/p/sobre-revista.html"),
    ("Revisão por Pares", "/p/revisao-por-pares.html"),
]
MENU_ABNT = [("Gerador de Referências", "/p/formatacao-abnt.html"),
             ("Guia ABNT", "/p/como-formatar-pelas-normas-da-abnt.html")]
MENU_INDEXADORES = [("Zenodo", "https://zenodo.org/communities/revistamultiacademica/records"),
                    ("OpenAire", "/p/openaire.html"),
                    ("Academia.edu", "https://independent.academia.edu/revmultiacademica")]

E = html.escape
AVISOS = []


# ---------------------------------------------------------------- UTILITÁRIOS
def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", sem_acento(unquote(s or "")).lower())


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", sem_acento(s).lower()).strip("-")
    return s or "item"


def texto_puro(h):
    h = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", h or "")
    h = re.sub(r"(?s)<!--.*?-->", " ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()


def cortar(s, n):
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


ATTR_RE = re.compile(r"""([\w:.\-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def atributos(tag):
    return {m.group(1).lower(): html.unescape(m.group(2) if m.group(2) is not None else
                                              m.group(3) if m.group(3) is not None else m.group(4))
            for m in ATTR_RE.finditer(tag)}


def ler_data(s):
    """Aceita 2025/11/20, 2025-11-20, 2025-11-20T10:00:00-03:00, 2025/11, 2025."""
    if not s:
        return None
    m = re.match(r"\s*(\d{4})(?:[/\-.](\d{1,2}))?(?:[/\-.](\d{1,2}))?", s)
    if not m:
        return None
    a, me, d = int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1)
    try:
        return datetime(a, me, d)
    except ValueError:
        return datetime(a, 1, 1)


MESES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."]


def escrever(caminho_rel, conteudo):
    destino = SAIDA / caminho_rel.lstrip("/")
    if caminho_rel.endswith("/"):
        destino = destino / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")


# ---------------------------------------------------------------- SEÇÕES
class Secao:
    def __init__(self, tipo, nome, url, titulo, grupo=None):
        self.tipo, self.nome, self.url, self.titulo, self.grupo = tipo, nome, url, titulo, grupo
        self.labels = set()
        self.artigos = []


SECOES = {}       # norm(label) -> Secao
SECOES_LISTA = []


def nova_secao(labels, *args, **kw):
    s = Secao(*args, **kw)
    for l in labels:
        s.labels.add(l)
        SECOES[norm(l)] = s
    SECOES_LISTA.append(s)
    return s


def montar_secoes():
    for label, n in VOLUMES.items():
        nova_secao([label], "volume", f"v. {n} ({ANO_BASE_VOLUME + n})", f"/volume/{n}/",
                   f"Volume: v. {n} ({ANO_BASE_VOLUME + n})")
    for grupo, itens in GRUPOS_AREAS:
        for label, nome in itens:
            nova_secao([label], "area", nome, f"/area/{slugify(nome)}/", f"Área: {nome}", grupo)
    nova_secao([UNIGRANDE_GERAL], "unigrande-geral", UNIGRANDE_NOME, "/unigrande/", UNIGRANDE_NOME)
    for grupo, itens in UNIGRANDE_GRUPOS:
        for label, nome in itens:
            nova_secao([label], "unigrande", nome, f"/unigrande/{slugify(nome)}/",
                       f"Curso: {nome} - UniGrande", grupo)
    nova_secao([UNIP_GERAL], "unip-geral", UNIP_NOME, "/unip-imperatriz/", UNIP_NOME)
    for label, nome in UNIP_CURSOS:
        nova_secao([label], "unip", nome, f"/unip-imperatriz/{slugify(nome)}/", f"Curso: {nome} - UNIP")


ROTULOS_IGNORADOS = {norm(x) for x in ("poemas", "CIÊNCIAS JURÍDICAS", "Ciências Sociais Aplicadas")}
TITULOS_PAGINAS = {
    "openaire": "Artigos na OpenAIRE",
    "dois-revista-multiacademica-root": "Lista de artigos",
    "como-formatar-pelas-normas-da-abnt": "Como formatar pelas normas da ABNT",
    "guia-abnt": "Guia ABNT",
    "formatacao-abnt": "Gerador de Referências ABNT",
    "equipe-editorial": "Equipe Editorial",
    "sobre-revista": "Sobre a Revista",
    "submissoes": "Submissões",
    "revisao-por-pares": "Revisão por Pares",
}


def secao_do_label(label):
    k = norm(label)
    if k in ROTULOS_IGNORADOS:
        return None
    if k in SECOES:
        SECOES[k].labels.add(label)
        return SECOES[k]
    # rótulos que não estão no menu viram páginas de tema
    s = nova_secao([label], "tema", label, f"/tema/{slugify(label)}/", f"Tema: {label}")
    return s


def volume_secao(n):
    for s in SECOES_LISTA:
        if s.tipo == "volume" and s.url == f"/volume/{n}/":
            return s
    s = nova_secao([f"volume{n:02d}"], "volume", f"v. {n} ({ANO_BASE_VOLUME + n})", f"/volume/{n}/",
                   f"Volume: v. {n} ({ANO_BASE_VOLUME + n})")
    return s


# ---------------------------------------------------------------- LEITURA DO XML
ATOM = "{http://www.w3.org/2005/Atom}"


def ler_backup(caminho):
    """Lê os dois formatos de backup do Blogger (antigo e o novo, de 2020+)."""
    raiz = ET.parse(caminho).getroot()
    itens = []
    for e in raiz.iter(ATOM + "entry"):
        tipo, status, arquivo, labels, link = None, "LIVE", None, [], None
        for c in e:
            tag = c.tag
            local = tag.split("}")[-1]
            if "blogger" in tag and local == "type":
                tipo = (c.text or "").strip().upper()
            elif "blogger" in tag and local == "status":
                status = (c.text or "").strip().upper()
            elif "blogger" in tag and local == "filename":
                arquivo = (c.text or "").strip()
            elif tag == ATOM + "category":
                esquema, termo = c.get("scheme", ""), c.get("term", "")
                if esquema.endswith("#kind"):
                    tipo = ("POST" if termo.endswith("#post") else "PAGE" if termo.endswith("#page")
                            else "OUTRO")
                elif termo:
                    labels.append(termo)
            elif tag == ATOM + "link" and c.get("rel") == "alternate":
                link = c.get("href")
            elif local == "control":
                for d in c:
                    if d.tag.endswith("draft") and (d.text or "").strip() == "yes":
                        status = "DRAFT"
        if tipo not in ("POST", "PAGE") or status not in ("LIVE", ""):
            continue
        if not arquivo and link:
            arquivo = urlparse(link).path
        if not arquivo:
            continue  # rascunho sem endereço
        titulo = (e.findtext(ATOM + "title") or "").strip()
        conteudo = e.findtext(ATOM + "content") or ""
        publicado = e.findtext(ATOM + "published") or ""
        atualizado = e.findtext(ATOM + "updated") or publicado
        itens.append(dict(tipo=tipo, arquivo=arquivo, titulo=titulo, html=conteudo, labels=labels,
                          publicado=publicado, atualizado=atualizado))
    return itens


# ---------------------------------------------------------------- ARTIGOS
META_RE = re.compile(r"<meta\b[^>]*>", re.I)
ZENODO_RE = [re.compile(r"zenodo\.org/(?:api/)?records?/(\d+)", re.I),
             re.compile(r"10\.5281/zenodo\.(\d+)", re.I)]
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)", re.I)


class Artigo:
    pass


def extrair_metas(h):
    metas = {}
    for tag in META_RE.findall(h):
        a = atributos(tag)
        nome = (a.get("name") or a.get("property") or "").strip()
        if nome and "content" in a:
            metas.setdefault(nome.lower(), []).append(a["content"].strip())
    corpo = META_RE.sub("", h)
    # os posts trazem <head>/<body> colados no texto: remove só as marcações de estrutura
    corpo = re.sub(r"(?is)<title\b.*?</title>", "", corpo)
    corpo = re.sub(r"(?is)</?(?:html|head|body)\b[^>]*>|<!DOCTYPE[^>]*>", "", corpo)
    corpo = re.sub(r"(?s)<!--\s*Google Scholar[^>]*-->", "", corpo)
    return metas, corpo


def separar_autores(lista):
    autores = []
    for item in lista:
        for p in re.split(r"\s*;\s*", item):
            if p.strip():
                autores.append(re.sub(r"\s+", " ", p.strip()))
    return autores


def nome_abnt(nome):
    if "," in nome:
        sob, pre = [x.strip() for x in nome.split(",", 1)]
        return f"{sob.upper()}, {pre}"
    partes = nome.split()
    if len(partes) == 1:
        return partes[0].upper()
    sufixos = {"junior", "júnior", "jr", "jr.", "filho", "neto", "sobrinho"}
    if partes[-1].lower() in sufixos and len(partes) > 2:
        return f"{partes[-2].upper()} {partes[-1].upper()}, {' '.join(partes[:-2])}"
    return f"{partes[-1].upper()}, {' '.join(partes[:-1])}"


def nome_exibicao(nome):
    if "," in nome:
        sob, pre = [x.strip() for x in nome.split(",", 1)]
        return f"{pre} {sob}"
    return nome


def processar_artigo(item):
    a = Artigo()
    metas, corpo = extrair_metas(item["html"])
    m1 = lambda k: (metas.get(k) or [""])[0]
    a.arquivo_antigo = item["arquivo"]
    base = item["arquivo"].rstrip("/").split("/")[-1]
    base = re.sub(r"\.html?$", "", base)
    a.slug = slugify(base)
    # endereço indicado na ficha antiga (muitas vezes errado): vira redirecionamento,
    # e, se o post tinha endereço só numérico, empresta um nome descritivo
    a.caminho_ficha = ""
    ficha = urlparse(m1("citation_abstract_html_url")).path
    if re.fullmatch(r"/\d{4}/\d{2}/[^/]+\.html", ficha or "") and ficha != item["arquivo"]:
        a.caminho_ficha = ficha
        desc = slugify(ficha.rsplit("/", 1)[-1][:-5])
        if a.slug.isdigit() and not desc.isdigit():
            a.slug = desc
    a.titulo = m1("citation_title") or m1("dc.title") or item["titulo"] or "Sem título"
    a.autores = [nome_exibicao(x) for x in separar_autores(
        metas.get("citation_author", []) + metas.get("citation_authors", []) or metas.get("dc.creator", []))]
    bruto = m1("citation_publication_date") or m1("citation_date") or m1("citation_online_date")
    a.data = ler_data(bruto) or ler_data(item["publicado"]) or datetime(2023, 1, 1)
    # quando a ficha só traz o ano, o site mostra só o ano (não inventa dia e mês)
    a.so_ano = bool(re.fullmatch(r"\s*\d{4}\s*", bruto or ""))
    a.publicado_blog = ler_data(item["publicado"]) or a.data
    a.data_iso = a.publicado_blog.strftime("%Y-%m-%d")
    a.atualizado = item["atualizado"][:10] if item["atualizado"] else a.data_iso
    a.labels = item["labels"]
    a.secoes = []
    vol = None
    for l in a.labels:
        if norm(l) in {norm(k) for k in VOLUMES}:
            vol = VOLUMES[next(k for k in VOLUMES if norm(k) == norm(l))]
    if not vol and m1("citation_volume").isdigit():
        vol = int(m1("citation_volume"))
    if not vol:
        vol = max(1, a.data.year - ANO_BASE_VOLUME)
    a.volume = vol
    a.numero = m1("citation_issue")
    a.paginas = (m1("citation_firstpage"), m1("citation_lastpage"))
    a.palavras = [p.strip() for k in metas.get("citation_keywords", []) for p in re.split(r"[;,]", k) if p.strip()]
    a.idioma = m1("citation_language") or IDIOMA
    # DOI
    doi = m1("citation_doi") or m1("dc.identifier")
    if not doi:
        mm = DOI_RE.search(item["html"])
        doi = mm.group(1) if mm else ""
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi.strip(), flags=re.I).rstrip(".,;)")
    a.doi = doi if doi.startswith("10.") else ""
    # Zenodo / PDF de origem
    a.pdf_externo = m1("citation_pdf_url")
    a.zenodo = ""
    for fonte in (a.doi, a.pdf_externo, item["html"]):
        for rx in ZENODO_RE:
            mm = rx.search(fonte or "")
            if mm:
                a.zenodo = mm.group(1)
                break
        if a.zenodo:
            break
    a.corpo = corpo
    resumo_meta = m1("citation_abstract") or m1("description") or m1("dc.description")
    texto = texto_puro(corpo)
    mm = re.search(r"\b(RESUMO|Resumo|ABSTRACT)\b[:\s\-–]*", texto)
    resumo = texto[mm.end():] if mm else texto
    if not a.palavras:  # palavras-chave escritas no texto do post
        mm = re.search(r"(?i:Palavras\s*[\-–—]?\s*chaves?)\s*[:.\-–]\s*(.{3,400}?)\s*(?:\b(?:ABSTRACT|Abstract|Keywords?|DOI|VISUALIZAR|BAIXAR|REFERÊNCIAS|INTRODUÇÃO)\b|$)", texto)
        if mm:
            a.palavras = [x.strip(" .") for x in re.split(r"\s*[;,]\s*|\.\s+", mm.group(1))
                          if 1 < len(x.strip(" .")) < 70][:10]
    a.resumo_curto = cortar(resumo_meta or resumo, 320)
    rc = resumo_meta or re.split(r"\b(?:(?i:Palavras\s*[\-–—]?\s*chaves?)|ABSTRACT|Abstract\s*:|INTRODUÇÃO|DOI\s*:|VISUALIZAR|BAIXAR|REFERÊNCIAS)", resumo)[0] or resumo
    a.resumo_completo = cortar(rc.strip(" :-–"), 4000)
    a.descricao = cortar(resumo_meta or resumo, 155)
    return a


# ---------------------------------------------------------------- ARTIGOS DO PAINEL (Pages CMS)
NOVOS = RAIZ / "artigos-novos"
UPLOADS = RAIZ / "uploads"


def opcoes_areas():
    """(nome mostrado no painel, rótulo interno) — usado no painel e no gerador."""
    ops = []
    for _, itens in GRUPOS_AREAS:
        ops += [(nome, label) for label, nome in itens]
    ops += [(f"{nome} (UNIP)", label) for label, nome in UNIP_CURSOS]
    for _, itens in UNIGRANDE_GRUPOS:
        ops += [(f"{nome} (UniGrande)", label) for label, nome in itens]
    return ops


def lista(v):
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip() for x in re.split(r"[;\n]", v) if x.strip()]
    return [str(x).strip() for x in v if str(x).strip()]


def paragrafos(txt):
    return "".join(f"<p>{E(b.strip())}</p>" for b in re.split(r"\n\s*\n", txt or "") if b.strip())


def processar_json(caminho):
    d = json.loads(caminho.read_text(encoding="utf-8"))
    a = Artigo()
    a.arquivo_antigo = ""
    a.caminho_ficha = ""
    a.titulo = (d.get("titulo") or "").strip() or caminho.stem
    a.slug = slugify(d.get("endereco") or caminho.stem)[:90].strip("-")
    a.autores = [nome_exibicao(x) for x in lista(d.get("autores"))]
    a.data = ler_data(str(d.get("data") or "")) or datetime.fromtimestamp(caminho.stat().st_mtime)
    a.so_ano = bool(re.fullmatch(r"\s*\d{4}\s*", str(d.get("data") or "")))
    a.publicado_blog = a.data
    a.data_iso = a.data.strftime("%Y-%m-%d")
    a.atualizado = a.data_iso
    mapa = {norm(n): l for n, l in opcoes_areas()}
    a.labels = [mapa.get(norm(x), x) for x in lista(d.get("areas"))]
    if any(norm(l).startswith("unip") for l in a.labels) and UNIP_GERAL not in a.labels:
        a.labels.append(UNIP_GERAL)
    a.secoes = []
    vol = d.get("volume")
    a.volume = int(vol) if str(vol or "").strip().isdigit() else max(1, a.data.year - ANO_BASE_VOLUME)
    a.numero = str(d.get("numero") or "").strip()
    a.paginas = ("", "")
    a.palavras = [k.strip(" .") for x in lista(d.get("palavras_chave")) for k in re.split(r"\.\s+|;\s*", x) if k.strip(" .")]
    a.idioma = IDIOMA
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", str(d.get("doi") or "").strip(), flags=re.I)
    a.doi = doi if doi.startswith("10.") else ""
    a.zenodo = ""
    for fonte in (str(d.get("zenodo") or ""), a.doi):
        for rx in ZENODO_RE:
            m = rx.search(fonte)
            if m and not a.zenodo:
                a.zenodo = m.group(1)
    a.pdf_externo = ""
    pdf = str(d.get("pdf") or "").strip().lstrip("/")
    a.pdf_arquivo = (RAIZ / pdf) if pdf and (RAIZ / pdf).is_file() else None
    corpo = ""
    if d.get("resumo"):
        corpo += "<h3>RESUMO</h3>" + paragrafos(d["resumo"])
        if a.palavras:
            corpo += f"<p><b>Palavras-chave:</b> {E('; '.join(a.palavras))}.</p>"
    if d.get("abstract"):
        corpo += "<h3>ABSTRACT</h3>" + paragrafos(d["abstract"])
        if lista(d.get("keywords")):
            corpo += f"<p><b>Keywords:</b> {E('; '.join(lista(d.get('keywords'))))}.</p>"
    if a.doi:
        corpo += f"<p><b>DOI:</b> <a href='https://doi.org/{E(a.doi, quote=True)}'>{E(a.doi)}</a></p>"
    corpo += d.get("texto") or ""
    a.corpo = corpo
    resumo = (d.get("resumo") or "").strip() or texto_puro(corpo)
    a.resumo_curto = cortar(re.sub(r"\s+", " ", resumo), 320)
    a.resumo_completo = cortar(re.sub(r"\s+", " ", resumo), 4000)
    a.licenca = str(d.get("licenca") or "")
    a.descricao = cortar(re.sub(r"\s+", " ", resumo), 155)
    return a


def ler_artigos_novos():
    if not NOVOS.exists():
        return []
    out = []
    for f in sorted(NOVOS.glob("*.json")):
        try:
            out.append(processar_json(f))
        except Exception as e:  # noqa: BLE001
            AVISOS.append(f"ERRO ao ler {f.name}: {e}")
    return out


def localizar_pdf(a):
    if getattr(a, "pdf_arquivo", None):
        return a.pdf_arquivo
    for nome in (f"{a.slug}.pdf", f"{a.zenodo}.pdf" if a.zenodo else None):
        if nome and (PDFS / nome).exists():
            return PDFS / nome
    return None


# ---------------------------------------------------------------- LINKS ANTIGOS → NOVOS
MAPA_CAMINHOS = {}   # caminho antigo -> novo


def novo_endereco(url):
    if not url or url.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return url
    p = urlparse(url)
    if p.netloc and p.netloc.lower() not in DOMINIOS_ANTIGOS:
        return url
    caminho = p.path or "/"
    if caminho in MAPA_CAMINHOS:
        return MAPA_CAMINHOS[caminho] + (("#" + p.fragment) if p.fragment else "")
    m = re.match(r"^/search/label/([^/?#]+)", caminho)
    if m:
        k = norm(m.group(1))
        if k in SECOES:
            return SECOES[k].url
    if caminho.startswith("/search"):
        q = re.search(r"(?:^|&)q=([^&]*)", p.query or "")
        return "/busca/" + (f"?q={q.group(1)}" if q else "")
    m = re.match(r"^/p/([^/]+?)(?:\.html)?$", caminho)
    if m:
        return f"/p/{m.group(1)}/"
    if not p.netloc:
        return url
    return caminho + (("?" + p.query) if p.query else "") + (("#" + p.fragment) if p.fragment else "")


HREF_RE = re.compile(r"""(\s(?:href|action)\s*=\s*)(["'])(.*?)\2""", re.I | re.S)


def reescrever_links(h):
    return HREF_RE.sub(lambda m: m.group(1) + m.group(2) +
                       E(novo_endereco(html.unescape(m.group(3))), quote=True) + m.group(2), h)


# ---------------------------------------------------------------- MODELOS HTML
def link_menu(texto, caminho):
    return f"<a href='{E(novo_endereco(caminho))}'>{E(texto)}</a>"


def menu():
    vols = "".join(f"<a href='{s.url}'>{E(s.nome)}</a>" for s in
                   sorted([s for s in SECOES_LISTA if s.tipo == "volume"], key=lambda s: s.url))
    inst = "".join(link_menu(t, c) for t, c in MENU_FIXO)
    abnt = "".join(link_menu(t, c) for t, c in MENU_ABNT)
    idx = "".join(link_menu(t, c) for t, c in MENU_INDEXADORES)
    return f"""<nav id='main-nav' aria-label='Menu principal'><div class='nav-container'>
<a href='/'><i class='fas fa-home'></i> Início</a>
<a href='/p/submissoes/'><i class='fas fa-pen'></i> Submissões</a>
<div class='dropdown'><a class='dropdown-toggle' href='/instituicoes/'>Universidades <i class='fas fa-chevron-down'></i></a>
<div class='dropdown-content'><a href='/unigrande/'>UniGrande - Grajaú-MA</a><a href='/unip-imperatriz/'>UNIP - Imperatriz</a></div></div>
<div class='dropdown'><a class='dropdown-toggle' href='/volumes/'>Volumes <i class='fas fa-chevron-down'></i></a>
<div class='dropdown-content'>{vols}</div></div>
<div class='dropdown'><a class='dropdown-toggle' href='/p/sobre-revista/'>Institucional <i class='fas fa-chevron-down'></i></a>
<div class='dropdown-content'>{inst}</div></div>
<div class='dropdown'><a class='dropdown-toggle' href='/p/formatacao-abnt/'>ABNT <i class='fas fa-chevron-down'></i></a>
<div class='dropdown-content'>{abnt}</div></div>
<div class='dropdown'><a class='dropdown-toggle' href='/p/openaire/'>Indexadores <i class='fas fa-chevron-down'></i></a>
<div class='dropdown-content'>{idx}</div></div>
</div></nav>"""


def barra_busca():
    return """<div class='search-bar'><form action='/busca/' method='get' role='search'>
<input aria-label='Pesquisar' name='q' placeholder='Pesquise artigos, autores ou temas...' type='search'/>
<button type='submit'><i class='fas fa-search'></i> <span>Buscar</span></button></form></div>"""


def bloco_areas(titulo, grupos, tipo):
    html_grupos = ""
    for grupo, itens in grupos:
        links = ""
        for label, nome in itens:
            s = SECOES.get(norm(label))
            if s:
                links += f"<a href='{s.url}'>{E(nome)}</a>"
        html_grupos += (f"<div class='dropdown'><a class='dropdown-toggle' href='#'>{E(grupo)} "
                        f"<i class='fas fa-chevron-down'></i></a><div class='dropdown-content'>{links}</div></div>")
    return f"<section class='areas'><h2>{E(titulo)}</h2><div class='area-buttons'>{html_grupos}</div></section>"


def mensagem(texto):
    return (f"<div class='academic-message'><div class='academic-content'><h2>Periódico Científico Institucional</h2>"
            f"<p class='academic-text'>{texto}</p></div></div>")


ARTIGOS_SITE = []        # preenchido em construir()
_MAIS_LIDOS_CACHE = None
ARQ_ESTATISTICAS = RAIZ / "estatisticas.csv"   # totais acumulados por plataforma (mostrados em cada artigo)
ARQ_MES = RAIZ / "mais-lidos-mes.csv"          # leituras só do mês (endereco;leituras_mes) para a caixa do mês
QTD_MAIS_LIDOS = 4
COLUNAS_NUMEROS = ["site_visitas", "zenodo_visualizacoes", "zenodo_downloads",
                   "academia_visualizacoes", "academia_downloads", "outras_visualizacoes", "outros_downloads"]


def artigo_do_caminho(caminho):
    """Acha o artigo de um endereço do site (atual, antigo do Blogger ou do PDF)."""
    caminho = urlparse(caminho).path or "/"
    for a in ARTIGOS_SITE:
        if caminho == a.url or caminho.startswith(a.url):
            return a
    destino = MAPA_CAMINHOS.get(caminho) or MAPA_CAMINHOS.get(caminho.rstrip("/"))
    if destino:
        return next((a for a in ARTIGOS_SITE if a.url == destino), None)
    return None


def autores_curto(a):
    if not a.autores:
        return ""
    return a.autores[0] + (" et al." if len(a.autores) > 2 else (f"; {a.autores[1]}" if len(a.autores) == 2 else ""))


ROTULO_TOTAL = "leituras"   # nome mostrado no site para a soma de visualizações + downloads
_TOTAIS_CACHE = None


def fmt_milhar(n):
    return f"{n:,}".replace(",", ".")


def total_acessos(a):
    global _TOTAIS_CACHE
    if _TOTAIS_CACHE is None:
        _TOTAIS_CACHE = ler_estatisticas()
    return _TOTAIS_CACHE.get(a.url, 0)


def ler_estatisticas():
    """Lê estatisticas.csv (separado por ponto e vírgula) → {url do artigo: total}."""
    import csv
    totais = {}
    if not ARQ_ESTATISTICAS.exists():
        return totais
    with ARQ_ESTATISTICAS.open(encoding="utf-8-sig", newline="") as f:
        for n, linha in enumerate(csv.DictReader(f, delimiter=";"), 2):
            a = artigo_do_caminho((linha.get("endereco") or "").strip())
            if not a:
                if (linha.get("endereco") or "").strip():
                    AVISOS.append(f"estatisticas.csv linha {n}: endereço não encontrado ({linha.get('endereco')})")
                continue
            total = 0
            for c in COLUNAS_NUMEROS:
                v = re.sub(r"[^\d]", "", str(linha.get(c) or ""))  # aceita 1.234 ou 1 234
                total += int(v) if v else 0
            totais[a.url] = totais.get(a.url, 0) + total
    return totais


def mais_lidos():
    """Lista (url, título, autores, área): os artigos com mais visitas + downloads somados
    em estatisticas.csv, completando com a lista fixa enquanto houver poucos números."""
    global _MAIS_LIDOS_CACHE
    if _MAIS_LIDOS_CACHE is not None:
        return _MAIS_LIDOS_CACHE
    lista, vistos = [], set()
    totais = ler_estatisticas()
    sufixo = ""
    if ARQ_MES.exists():  # ranking do mês, calculado pela diferença entre dois meses
        import csv
        mes = {}
        with ARQ_MES.open(encoding="utf-8-sig", newline="") as f:
            for linha in csv.DictReader(f, delimiter=";"):
                a = artigo_do_caminho((linha.get("endereco") or "").strip())
                v = re.sub(r"[^\d]", "", str(linha.get("leituras_mes") or ""))
                if a and v:
                    mes[a.url] = mes.get(a.url, 0) + int(v)
        if any(mes.values()):
            totais, sufixo = mes, " no mês"
    por_url = {a.url: a for a in ARTIGOS_SITE}
    for url, total in sorted(totais.items(), key=lambda kv: (kv[1], ordem(por_url[kv[0]])), reverse=True):
        if total <= 0 or len(lista) >= QTD_MAIS_LIDOS:
            break
        a = por_url[url]
        vistos.add(url)
        lista.append((url, a.titulo, autores_curto(a), rotulo_principal(a), total, sufixo))
    for antigo, titulo, autores, area in MAIS_LIDOS:  # complemento fixo
        if len(lista) >= QTD_MAIS_LIDOS:
            break
        url = MAPA_CAMINHOS.get(antigo) or MAPA_CAMINHOS.get(antigo.rstrip("/")) or novo_endereco(antigo)
        if url not in vistos:
            vistos.add(url)
            lista.append((url, titulo, autores, area, 0, ""))
    _MAIS_LIDOS_CACHE = lista
    return lista


def sidebar_padrao():
    itens = ""
    for url, titulo, autores, area, total, sufixo in mais_lidos():
        cont = f" · <span class='n'>{fmt_milhar(total)} {ROTULO_TOTAL}{sufixo}</span>" if total else ""
        itens += (f"<li><a href='{E(url)}'><div class='t'>{E(titulo)}</div><div class='a'>{E(autores)}</div>"
                  f"<span class='l'>{E(area)}</span>{cont}</a></li>")
    return f"""<div class='sidebar-widget destaque'><h2 class='widget-title' style='color:#fff;border-color:#fff'>Chamada de trabalhos</h2>
<p>A Revista MultiAcadêmica recebe artigos em fluxo contínuo. Contribua com a comunidade científica!</p>
<a class='botao-submeter' href='/p/submissoes/'>SUBMETER ARTIGO</a></div>
<div class='sidebar-widget'><h2 class='widget-title'>📖 Artigos mais lidos do mês</h2><ul class='mais-lidos'>{itens}</ul></div>"""


def sidebar_unip():
    links = "".join(f"<a class='curso-link' href='{SECOES[norm(l)].url}'>{E(n)}</a>" for l, n in UNIP_CURSOS)
    return f"<div class='sidebar-widget'><h2 class='widget-title'>Cursos UNIP - Imperatriz</h2><div class='cursos-sidebar'>{links}</div></div>"


def pagina(titulo, corpo, caminho, descricao="", head_extra="", antes="", sidebar=None, classe_grid="",
           titulo_completo=False, indexar=True):
    t = titulo if titulo_completo else (f"{titulo} | {REVISTA}" if titulo else f"{REVISTA} - ISSN {ISSN}")
    sidebar = sidebar_padrao() if sidebar is None else sidebar
    desc = descricao or f"{REVISTA} (ISSN {ISSN}) — periódico científico multidisciplinar de acesso aberto. {SLOGAN}."
    robots = "" if indexar else "<meta name='robots' content='noindex, follow'/>"
    return f"""<!DOCTYPE html>
<html lang='pt-BR'>
<head>
<meta charset='utf-8'/>
<meta name='viewport' content='width=device-width, initial-scale=1'/>
<meta name='format-detection' content='telephone=no, date=no, address=no, email=no'/>
<title>{E(t)}</title>
<meta name='description' content='{E(desc, quote=True)}'/>
<link rel='canonical' href='{SITE_URL}{caminho}'/>
{robots}
{head_extra}
<meta property='og:site_name' content='{E(REVISTA)}'/>
<meta property='og:title' content='{E(titulo or REVISTA, quote=True)}'/>
<meta property='og:url' content='{SITE_URL}{caminho}'/>
<link rel='alternate' type='application/atom+xml' title='{E(REVISTA)}' href='/feed.xml'/>
<link rel='preconnect' href='https://fonts.googleapis.com'/>
<link href='https://fonts.googleapis.com/css2?family=Crimson+Pro:ital,wght@0,400;0,600;0,700;1,400&amp;family=Inter:wght@300;400;500;600;700&amp;display=swap' rel='stylesheet'/>
<link href='https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css' rel='stylesheet'/>
<link href='/assets/style.css' rel='stylesheet'/>
</head>
<body>
<div class='top-bar'><div class='top-bar-container'><span>Portal de Periódicos Científicos</span><span>Acesso Aberto (Open Access)</span></div></div>
<header class='cabecalho'><div class='logo-title'><a href='/'>Revista MultiAcadêmica - <strong>ISSN: {ISSN}</strong></a></div>
<div class='issn-text'>{E(SLOGAN)}</div></header>
{menu()}
{antes}
<div class='main-content {classe_grid}'>
<main>
{corpo}
</main>
<aside>{sidebar}</aside>
</div>
<footer class='rodape'>&#169; {datetime.now().year} {E(REVISTA)} &#8212; {E(SLOGAN)}. ISSN {ISSN}.
<br/><a href='/artigos/'>Todos os artigos</a> · <a href='/volumes/'>Volumes</a> · <a href='/p/sobre-revista/'>Sobre a revista</a> · <a href='/oai?verb=Identify'>OAI-PMH</a> · <a href='/feed.xml'>Feed</a>
<br/>Conteúdo em acesso aberto sob licença <a rel='license' href='{LICENCA_URL}'>{LICENCA_NOME}</a> · Contato: {EMAIL}</footer>
<script src='/assets/app.js' defer></script>
</body>
</html>
"""


def info_publicacao(a, curta=False):
    partes = [f"v. {a.volume}"]
    if a.numero:
        partes.append(f"n. {a.numero}")
    partes.append(str(a.data.year))
    return ", ".join(partes)


def rotulo_principal(a):
    for s in a.secoes:
        if s.tipo in ("area", "unigrande", "unip", "tema"):
            return s.nome
    return ""


def card(a):
    autores = "; ".join(a.autores) if a.autores else ""
    meta = " · ".join(x for x in (autores, f"{REVISTA}, {info_publicacao(a)}") if x)
    rot = rotulo_principal(a)
    return f"""<article class='article-card'>
{f"<span class='label-tag'>{E(rot)}</span>" if rot else ""}
<h2><a href='{a.url}'>{E(a.titulo)}</a></h2>
<div class='meta-info'>{E(meta)}</div>
<div class='summary-text'>{E(a.resumo_curto)}</div>
<a class='pdf-button' href='{a.url}'><i class='fa-solid fa-file-lines'></i> RESUMO E TEXTO COMPLETO</a>
</article>"""


def lista_cards(artigos, uma_coluna=True):
    if not artigos:
        return "<div class='vazio'>Nenhum artigo publicado nesta seção ainda.</div>"
    return "<div class='lista-artigos uma-coluna'>" + "".join(card(a) for a in artigos) + "</div>"


def ordem(a):
    return (a.data, a.publicado_blog)


def url_pagina(base, n):
    return base if n == 1 else f"{base}pagina/{n}/"


def paginador(base, n, total):
    if total <= 1:
        return ""
    itens = []
    if n > 1:
        itens.append(f"<a class='pdf-button' rel='prev' href='{url_pagina(base, n - 1)}'><i class='fas fa-arrow-left'></i> ANTERIOR</a>")
    if n < total:
        itens.append(f"<a class='pdf-button' rel='next' href='{url_pagina(base, n + 1)}'>PRÓXIMA <i class='fas fa-arrow-right'></i></a>")
    return f"<nav class='paginacao' aria-label='Páginas'>{''.join(itens)}</nav>"


def escrever_lista(base, titulo, h1, artigos, descricao="", **kw):
    """Escreve a lista paginada: base, base/pagina/2/, base/pagina/3/ ..."""
    artigos = sorted(artigos, key=ordem, reverse=True)
    blocos = [artigos[i:i + POR_PAGINA] for i in range(0, len(artigos), POR_PAGINA)] or [[]]
    total = len(blocos)
    for n, bloco in enumerate(blocos, 1):
        url = url_pagina(base, n)
        head = kw.pop("head_extra", "") if n == 1 else ""
        if n > 1:
            head += f"<link rel='prev' href='{SITE_URL}{url_pagina(base, n - 1)}'/>"
        if n < total:
            head += f"<link rel='next' href='{SITE_URL}{url_pagina(base, n + 1)}'/>"
        sufixo = f" — página {n} de {total}" if n > 1 else ""
        corpo = (f"<h1 class='volume-title'>{E(h1)}{E(sufixo)}</h1>" if h1 else "") + lista_cards(bloco) + paginador(base, n, total)
        escrever(url, pagina((titulo + sufixo) if titulo else (f"Artigos{sufixo}" if n > 1 else ""), corpo, url,
                             descricao=descricao, head_extra=head, **kw))


def data_txt(a):
    if a.so_ano:
        return f"Ano: {a.data.year}"
    return f"Publicado em {a.data.day:02d}/{a.data.month:02d}/{a.data.year}"


def tabela_openaire(artigos):
    linhas = ""
    for a in artigos:
        link = (f"<a href='https://explore.openaire.eu/search/result?pid={quote(a.doi)}'>OpenAIRE</a>"
                if a.doi else "—")
        linhas += (f"<tr><td><a href='{a.url}'><strong>{E(a.titulo)}</strong></a><br/>"
                   f"<small>{E('; '.join(a.autores))} — v. {a.volume}, {a.data.year}</small></td><td>{link}</td></tr>")
    return (f"<p>Artigos da {E(REVISTA)} com registro na OpenAIRE (via DOI do Zenodo).</p>"
            f"<table><thead><tr><th>Artigo</th><th>Acesso</th></tr></thead><tbody>{linhas}</tbody></table>")


def citacao_abnt(a):
    nomes = [nome_abnt(n) for n in a.autores]
    if len(nomes) > 3:
        autores = nomes[0] + " et al."
    else:
        autores = "; ".join(nomes)
    partes = []
    if autores:
        partes.append(E(autores) + ("" if autores.endswith(".") else "."))
    partes.append(f"{E(a.titulo)}. <strong>{E(REVISTA)}</strong>, v. {a.volume}")
    s = " ".join(partes)
    if a.numero:
        s += f", n. {E(a.numero)}"
    if a.paginas[0]:
        s += f", p. {E(a.paginas[0])}" + (f"-{E(a.paginas[1])}" if a.paginas[1] else "")
    s += f", {a.data.year}." if a.so_ano else f", {MESES[a.data.month - 1]} {a.data.year}."
    if a.doi:
        s += f" DOI: {E(a.doi)}."
    s += f" Disponível em: {SITE_URL}{a.url}."
    return s


def meta_artigo(a):
    m = []
    add = lambda n, v: m.append(f"<meta name='{n}' content='{E(str(v), quote=True)}'/>") if v else None
    add("citation_title", a.titulo)
    for au in a.autores:
        add("citation_author", au)
    add("citation_publication_date", str(a.data.year) if a.so_ano else a.data.strftime("%Y/%m/%d"))
    add("citation_online_date", a.data_iso.replace("-", "/"))
    add("citation_journal_title", REVISTA)
    add("citation_journal_abbrev", "Rev. MultiAcad.")
    add("citation_publisher", EDITORA)
    add("citation_issn", ISSN)
    add("citation_volume", a.volume)
    add("citation_issue", a.numero)
    add("citation_firstpage", a.paginas[0])
    add("citation_lastpage", a.paginas[1])
    add("citation_doi", a.doi)
    add("citation_language", a.idioma)
    if a.palavras:
        add("citation_keywords", "; ".join(a.palavras))
    add("citation_abstract_html_url", f"{SITE_URL}{a.url}")
    add("citation_fulltext_html_url", f"{SITE_URL}{a.url}")
    add("citation_abstract", getattr(a, "resumo_completo", ""))
    if a.pdf_local:
        add("citation_pdf_url", f"{SITE_URL}{a.url}{a.pdf_nome}")
    # Dublin Core (complementar)
    add("DC.title", a.titulo)
    for au in a.autores:
        add("DC.creator", au)
    add("DC.date", str(a.data.year) if a.so_ano else a.data.strftime("%Y-%m-%d"))
    add("DC.type", "Text.Serial.Journal")
    add("DC.source", REVISTA)
    add("DC.source.ISSN", ISSN)
    add("DC.language", a.idioma)
    if a.doi:
        add("DC.identifier.DOI", a.doi)
        add("DC.identifier", f"https://doi.org/{a.doi}")
    add("DC.description", getattr(a, "resumo_completo", ""))
    for k in a.palavras:
        add("DC.subject", k)
    add("DC.publisher", EDITORA)
    add("DC.rights", f"{LICENCA_NOME} — {LICENCA_URL}")
    add("DC.format", "application/pdf" if a.pdf_local else "text/html")
    # PRISM (usado por alguns agregadores)
    add("prism.publicationName", REVISTA)
    add("prism.issn", ISSN)
    add("prism.volume", a.volume)
    add("prism.number", a.numero)
    add("prism.doi", a.doi)
    add("prism.publicationDate", str(a.data.year) if a.so_ano else a.data.strftime("%Y-%m-%d"))
    m.append(f"<link rel='license' href='{LICENCA_URL}'/>")
    m.append("<meta property='og:type' content='article'/>")
    m.append(jsonld_artigo(a))
    return "\n".join(m)


def jsonld(obj):
    txt = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f"<script type='application/ld+json'>{txt}</script>"


def jsonld_revista():
    return jsonld({"@context": "https://schema.org", "@type": "Periodical", "name": REVISTA, "issn": ISSN,
                   "url": SITE_URL + "/", "publisher": {"@type": "Organization", "name": EDITORA, "email": EMAIL},
                   "inLanguage": "pt-BR", "isAccessibleForFree": True, "license": LICENCA_URL,
                   "description": f"{REVISTA}: periódico científico multidisciplinar de acesso aberto. {SLOGAN}."})


def jsonld_artigo(a):
    obj = {
        "@context": "https://schema.org", "@type": "ScholarlyArticle",
        "headline": a.titulo[:110], "name": a.titulo, "url": f"{SITE_URL}{a.url}",
        "author": [{"@type": "Person", "name": n} for n in a.autores],
        "datePublished": str(a.data.year) if a.so_ano else a.data.strftime("%Y-%m-%d"),
        "inLanguage": "pt-BR", "isAccessibleForFree": True, "license": LICENCA_URL,
        "publisher": {"@type": "Organization", "name": EDITORA},
        "isPartOf": {"@type": "PublicationVolume", "volumeNumber": str(a.volume),
                     "isPartOf": {"@type": "Periodical", "name": REVISTA, "issn": ISSN}},
    }
    if getattr(a, "resumo_completo", ""):
        obj["abstract"] = a.resumo_completo
    if a.palavras:
        obj["keywords"] = ", ".join(a.palavras)
    if a.doi:
        obj["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": a.doi}
        obj["sameAs"] = f"https://doi.org/{a.doi}"
    if a.pdf_local:
        obj["encoding"] = {"@type": "MediaObject", "encodingFormat": "application/pdf",
                           "contentUrl": f"{SITE_URL}{a.url}{a.pdf_nome}"}
    return jsonld(obj)


def ris(a):
    l = ["TY  - JOUR", f"TI  - {a.titulo}"] + [f"AU  - {sobrenome_primeiro(n)}" for n in a.autores]
    l += [f"PY  - {a.data.year}", f"DA  - {a.data.strftime('%Y/%m/%d') if not a.so_ano else a.data.year}",
          f"JO  - {REVISTA}", f"SN  - {ISSN}", f"VL  - {a.volume}"]
    if a.numero:
        l.append(f"IS  - {a.numero}")
    if a.doi:
        l.append(f"DO  - {a.doi}")
    l += [f"KW  - {k}" for k in a.palavras]
    if getattr(a, "resumo_completo", ""):
        l.append(f"AB  - {a.resumo_completo}")
    l += [f"UR  - {SITE_URL}{a.url}", "LA  - pt", f"PB  - {EDITORA}"]
    if a.pdf_local:
        l.append(f"L1  - {SITE_URL}{a.url}{a.pdf_nome}")
    l.append("ER  - ")
    return "\r\n".join(l) + "\r\n"


def sobrenome_primeiro(nome):
    """'Ana Beatriz Silva' -> 'Silva, Ana Beatriz' (formato preferido por Zotero/Mendeley)."""
    if "," in nome:
        return nome
    p = nome.split()
    if len(p) < 2:
        return nome
    k = 2 if p[-1].lower().strip(".") in {"junior", "júnior", "jr", "filho", "neto", "sobrinho"} and len(p) > 2 else 1
    return " ".join(p[-k:]) + ", " + " ".join(p[:-k])


def bibtex(a):
    def esc(t):
        return str(t).replace("\\", " ").replace("{", "").replace("}", "")
    chave = re.sub(r"[^a-z]", "", sem_acento((a.autores[0].split()[-1] if a.autores else "artigo")).lower()) + str(a.data.year)
    campos = [("title", a.titulo), ("author", " and ".join(sobrenome_primeiro(n) for n in a.autores)), ("journal", REVISTA), ("year", a.data.year),
              ("volume", a.volume), ("number", a.numero), ("issn", ISSN), ("doi", a.doi),
              ("url", f"{SITE_URL}{a.url}"), ("keywords", ", ".join(a.palavras)), ("language", "portuguese")]
    corpo = ",\n".join(f"  {k} = {{{esc(v)}}}" for k, v in campos if v)
    return f"@article{{{chave},\n{corpo}\n}}\n"


def pagina_artigo(a):
    autores = "; ".join(a.autores)
    botoes = ""
    if a.pdf_local:
        botoes += f"<a class='pdf-button cheio' href='{a.pdf_nome}'><i class='fa-solid fa-file-pdf'></i> PDF</a>"
    elif a.pdf_externo:
        botoes += f"<a class='pdf-button cheio' href='{E(a.pdf_externo, quote=True)}'><i class='fa-solid fa-file-pdf'></i> PDF</a>"
    if a.doi:
        botoes += f"<a class='pdf-button' href='https://doi.org/{E(a.doi, quote=True)}'><i class='fa-solid fa-link'></i> DOI: {E(a.doi)}</a>"
    if a.zenodo:
        botoes += f"<a class='pdf-button' href='https://zenodo.org/records/{a.zenodo}'><i class='fa-solid fa-database'></i> Zenodo</a>"

    sufixo = {"unip": " - UNIP", "unigrande": " - UniGrande"}
    secoes = ", ".join(f"<a href='{s.url}'>{E(s.nome + sufixo.get(s.tipo, ''))}</a>"
                       for s in a.secoes if s.tipo != "volume")
    pub = (f"{E(REVISTA)}, <a href='{volume_secao(a.volume).url}'>{info_publicacao(a)}</a> · "
           f"{data_txt(a)} · ISSN {ISSN}")
    if secoes:
        pub += f"<br/>{secoes}"
    tot = total_acessos(a)
    if tot:
        pub += (f"<br/><span class='acessos' title='Soma de visualizações e downloads no site da revista, "
                f"no Zenodo e no Academia.edu'><i class='fa-solid fa-chart-simple'></i> {fmt_milhar(tot)} {ROTULO_TOTAL}</span>")
    corpo = f"""<article class='post-inner'>
<h1>{E(a.titulo)}</h1>
<div class='ficha'>
{f"<div class='autores'>{E(autores)}</div>" if autores else ""}
<div class='publicacao'>{pub}</div>
<div class='botoes'>{botoes}</div>
</div>
<div class='post-body'>
{reescrever_links(a.corpo)}
</div>
<div class='como-citar'><h2>Como citar (ABNT)</h2><p>{citacao_abnt(a)}</p>
<p class='exportar'>Exportar citação: <a href='citacao.ris'>Mendeley / Zotero / EndNote (RIS)</a> · <a href='citacao.bib'>LaTeX (BibTeX)</a></p></div>
<p class='licenca'>Este artigo é publicado em acesso aberto sob a licença <a rel='license' href='{LICENCA_URL}'>Creative Commons Atribuição ({LICENCA_NOME})</a>.</p>
</article>"""
    sidebar = sidebar_unip() if any(s.tipo.startswith("unip") for s in a.secoes) else None
    return pagina(a.titulo, corpo, a.url, descricao=a.descricao, head_extra=meta_artigo(a), sidebar=sidebar)


def pagina_secao(s):
    antes = barra_busca()
    sidebar = None
    classe = ""
    if s.tipo in ("unigrande", "unigrande-geral"):
        antes += bloco_areas(UNIGRANDE_NOME, UNIGRANDE_GRUPOS, "unigrande")
        antes += mensagem(UNIGRANDE_MSG)
    elif s.tipo in ("unip", "unip-geral"):
        antes += mensagem(UNIP_MSG)
        sidebar = sidebar_unip()
        classe = "cursos-primeiro"
    else:
        antes += bloco_areas("Áreas de Conhecimento", GRUPOS_AREAS, "area")
    escrever_lista(s.url, s.titulo, s.titulo, s.artigos, antes=antes, sidebar=sidebar, classe_grid=classe,
                   descricao=f"Artigos publicados — {s.titulo} — {REVISTA} (ISSN {ISSN}).")


# ---------------------------------------------------------------- CONSTRUÇÃO
def construir():
    xmls = sorted(list(CONTEUDO.glob("*.xml")) + list(CONTEUDO.glob("*.atom"))) if CONTEUDO.exists() else []
    if not xmls and not (RAIZ / "artigos-novos").exists():
        sys.exit("ERRO: não há conteúdo (nem backup em conteudo/, nem artigos em artigos-novos/).")
    montar_secoes()
    itens = []
    for x in xmls:
        itens += ler_backup(x)
    posts = [i for i in itens if i["tipo"] == "POST"]
    paginas = [i for i in itens if i["tipo"] == "PAGE"]
    print(f"Backup lido: {len(posts)} artigos e {len(paginas)} páginas fixas.")

    novos = ler_artigos_novos()
    if novos:
        print(f"Painel: {len(novos)} artigo(s) em artigos-novos/.")
    artigos, usados, urls_usadas = [], set(), set()
    antigos = [processar_artigo(p) for p in posts]
    # artigo republicado pelo painel/DOI substitui o do Blogger (mesmo DOI), sem duplicar
    por_doi = {n.doi.lower(): n for n in novos if n.doi}
    mantidos = []
    for v in antigos:
        n = por_doi.get(v.doi.lower()) if v.doi else None
        if n:
            n.arquivo_antigo, n.caminho_ficha = v.arquivo_antigo, v.caminho_ficha
            n.slug = v.slug  # mantém o mesmo endereço
        else:
            mantidos.append(v)
    for a in mantidos + novos:
        base, n = a.slug, 2
        while a.slug in usados:
            a.slug = f"{base}-{n}"
            n += 1
        usados.add(a.slug)
        # endereço = número do DOI do Zenodo (ex.: /20361213/); sem DOI do Zenodo, usa o nome
        num = next((m.group(1) for rx in ZENODO_RE for m in [rx.search(a.doi or "")] if m), "") or a.zenodo
        # artigos já existentes (vindos do Blogger) mantêm o endereço atual; só os novos usam o número
        novo = not a.arquivo_antigo
        a.url = f"/{num}/" if novo and num and f"/{num}/" not in urls_usadas else f"/artigos/{a.slug}/"
        urls_usadas.add(a.url)
        for l in a.labels:
            if norm(l) in {norm(k) for k in VOLUMES}:
                continue
            s = secao_do_label(l)
            if s and s not in a.secoes:
                a.secoes.append(s)
        vs = volume_secao(a.volume)
        a.secoes.append(vs)
        for s in a.secoes:
            s.artigos.append(a)
        # UNIP/UniGrande: artigos de curso também aparecem na página geral
        if any(s.tipo == "unip" for s in a.secoes) and UNIP_GERAL:
            g = SECOES[norm(UNIP_GERAL)]
            if a not in g.artigos:
                g.artigos.append(a)
        if any(s.tipo == "unigrande" for s in a.secoes):
            g = SECOES[norm(UNIGRANDE_GERAL)]
            if a not in g.artigos:
                g.artigos.append(a)
        if a.arquivo_antigo:
            MAPA_CAMINHOS[a.arquivo_antigo] = a.url
        if a.caminho_ficha:
            MAPA_CAMINHOS[a.caminho_ficha] = a.url
        MAPA_CAMINHOS["/" + base] = a.url
        MAPA_CAMINHOS["/" + a.slug] = a.url
        artigos.append(a)
    for p in paginas:
        slug = slugify(re.sub(r"\.html?$", "", p["arquivo"].rstrip("/").split("/")[-1]))
        p["slug"] = slug
        MAPA_CAMINHOS[p["arquivo"]] = f"/p/{slug}/"
        if not p["titulo"]:
            h = re.search(r"(?is)<h[1-3]\b[^>]*>(.*?)</h[1-3]>", p["html"])
            p["titulo"] = TITULOS_PAGINAS.get(slug) or (texto_puro(h.group(1)) if h else slug.replace("-", " ").title())
        p["tem_titulo_proprio"] = bool(re.search(r"(?is)<h[1-2]\b", p["html"]))
    artigos.sort(key=lambda a: (a.data.year, a.publicado_blog), reverse=True)
    ARTIGOS_SITE[:] = artigos

    # pasta de saída
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    (SAIDA / "assets").mkdir(parents=True)
    for f in STATIC.iterdir():
        shutil.copy(f, SAIDA / "assets" / f.name)
    if UPLOADS.exists():
        shutil.copytree(UPLOADS, SAIDA / "uploads", ignore=shutil.ignore_patterns("*.pdf", "*.PDF"))

    # artigos + PDFs
    sem_pdf, sem_autor, pdf_grande = [], [], []
    for a in artigos:
        pdf = localizar_pdf(a)
        a.pdf_local = bool(pdf)
        a.pdf_nome = f"{a.slug}.pdf"
        destino = SAIDA / a.url.strip("/")
        destino.mkdir(parents=True, exist_ok=True)
        if pdf:
            shutil.copy(pdf, destino / a.pdf_nome)
            if pdf.stat().st_size > 5 * 1024 * 1024:
                pdf_grande.append(a)
        else:
            sem_pdf.append(a)
        if not a.autores:
            sem_autor.append(a)
        escrever(a.url, pagina_artigo(a))
        (destino / "citacao.ris").write_text(ris(a), encoding="utf-8")
        (destino / "citacao.bib").write_text(bibtex(a), encoding="utf-8")

    # seções
    for s in SECOES_LISTA:
        pagina_secao(s)

    # páginas fixas
    for p in paginas:
        conteudo = p["html"]
        if "rma-widget" in conteudo:  # widget que lia o feed do Blogger → tabela estática
            conteudo = tabela_openaire(artigos)
            p["tem_titulo_proprio"] = False
        h1 = "" if p["tem_titulo_proprio"] else f"<h1>{E(p['titulo'])}</h1>"
        corpo = (f"<article class='post-inner'>{h1}"
                 f"<div class='post-body'>{reescrever_links(conteudo)}</div></article>")
        escrever(f"/p/{p['slug']}/", pagina(p["titulo"], corpo, f"/p/{p['slug']}/",
                                            descricao=cortar(texto_puro(p["html"]), 155)))

    # início
    antes = barra_busca() + bloco_areas("Áreas de Conhecimento", GRUPOS_AREAS, "area")
    escrever_lista("/", "", "Artigos publicados", artigos, antes=antes, head_extra=jsonld_revista())

    # todos os artigos, por ano (navegação por data exigida pelo Google Acadêmico)
    por_ano = {}
    for a in artigos:
        por_ano.setdefault(a.data.year, []).append(a)
    blocos = ""
    for ano in sorted(por_ano, reverse=True):
        lis = "".join(f"<li><a href='{a.url}'>{E(a.titulo)}</a><div class='autores'>{E('; '.join(a.autores))}"
                      f" — v. {a.volume}, {a.data.year}</div></li>"
                      for a in por_ano[ano])
        blocos += f"<section class='lista-compacta' id='ano-{ano}'><h2>{ano}</h2><ul>{lis}</ul></section>"
    escrever("/artigos/", pagina("Todos os artigos", "<h1 class='volume-title'>Todos os artigos</h1>" + blocos,
                                 "/artigos/"))

    # volumes
    vols = sorted([s for s in SECOES_LISTA if s.tipo == "volume"], key=lambda s: int(s.url.split("/")[2]), reverse=True)
    lis = "".join(f"<li><a href='{s.url}'>{E(s.nome)}</a><div class='autores'>{len(s.artigos)} artigo(s)</div></li>"
                  for s in vols)
    escrever("/volumes/", pagina("Volumes", f"<h1 class='volume-title'>Volumes</h1><section class='lista-compacta'><ul>{lis}</ul></section>",
                                 "/volumes/"))
    inst = (f"<li><a href='/unigrande/'>{E(UNIGRANDE_NOME)}</a></li><li><a href='/unip-imperatriz/'>{E(UNIP_NOME)}</a></li>")
    escrever("/instituicoes/", pagina("Universidades parceiras",
                                      f"<h1 class='volume-title'>Universidades parceiras</h1><section class='lista-compacta'><ul>{inst}</ul></section>",
                                      "/instituicoes/"))

    # busca (feita no navegador; bloqueada para robôs no robots.txt)
    indice = [{"t": a.titulo, "a": "; ".join(a.autores), "u": a.url, "r": a.resumo_curto,
               "s": ", ".join(s.nome for s in a.secoes), "k": "; ".join(a.palavras)} for a in artigos]
    (SAIDA / "busca").mkdir(exist_ok=True)
    (SAIDA / "busca" / "indice.json").write_text(json.dumps(indice, ensure_ascii=False), encoding="utf-8")
    gerar_oai(artigos)
    escrever("/busca/", pagina("Busca", BUSCA_HTML, "/busca/", antes=barra_busca(), indexar=False))

    escrever("/404.html", pagina("Página não encontrada",
                                 "<div class='vazio'><h1 class='volume-title'>Página não encontrada</h1>"
                                 "<p>O endereço pode ter mudado. Use a busca ou veja <a href='/artigos/'>todos os artigos</a>.</p></div>",
                                 "/404.html", antes=barra_busca(), indexar=False))

    gerar_redirects(artigos, paginas)
    gerar_sitemap(artigos, paginas)
    gerar_feed(artigos)
    (SAIDA / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /busca/\n\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
    (SAIDA / "_headers").write_text("/assets/*\n  Cache-Control: public, max-age=86400\n/*.pdf\n  Content-Type: application/pdf\n"
        "/*/citacao.ris\n  Content-Type: application/x-research-info-systems; charset=utf-8\n"
        "/*/citacao.bib\n  Content-Type: application/x-bibtex; charset=utf-8\n"
        "/oai-dados.json\n  X-Robots-Tag: noindex\n",
                                    encoding="utf-8")

    # relatório
    linhas = [f"RELATÓRIO DA MIGRAÇÃO — {datetime.now():%d/%m/%Y %H:%M}",
              f"Artigos: {len(artigos)} | Páginas fixas: {len(paginas)} | Seções: {len(SECOES_LISTA)}", ""]
    linhas.append(f"Artigos SEM PDF local ({len(sem_pdf)}) — o Google Acadêmico prefere o PDF no próprio site:")
    linhas += [f"  - {a.slug}  (zenodo: {a.zenodo or 'não encontrado'})" for a in sem_pdf]
    linhas.append(f"\nArtigos SEM autor nas fichas citation_author ({len(sem_autor)}) — obrigatório para indexar:")
    linhas += [f"  - {a.slug}: {a.titulo}" for a in sem_autor]
    linhas.append(f"\nPDFs acima de 5 MB ({len(pdf_grande)}) — o Google Acadêmico ignora arquivos maiores:")
    linhas += [f"  - {a.slug}" for a in pdf_grande]
    temas = [s for s in SECOES_LISTA if s.tipo == "tema"]
    if temas:
        linhas.append(f"\nRótulos fora do menu (viraram páginas /tema/): " + ", ".join(sorted(s.nome for s in temas)))
    linhas += [""] + AVISOS
    (RAIZ / "relatorio.txt").write_text("\n".join(linhas), encoding="utf-8")
    print(f"Site gerado em public/  —  {len(artigos)} artigos, {len(artigos) - len(sem_pdf)} com PDF local, "
          f"{len(sem_autor)} sem autor. Detalhes em relatorio.txt")


def gerar_oai(artigos):
    """Dados lidos pelo endpoint OAI-PMH (functions/oai.js) — coleta por BASE, OpenAIRE, CORE etc."""
    prefixo = {"volume": "volume", "area": "area", "unip": "unip", "unip-geral": "unip",
               "unigrande": "unigrande", "unigrande-geral": "unigrande", "tema": "tema"}
    nomes_pai = {"volume": "Volumes", "area": "Áreas de conhecimento", "unip": UNIP_NOME,
                 "unigrande": UNIGRANDE_NOME, "tema": "Temas"}
    def spec(sec):
        pai = prefixo[sec.tipo]
        if sec.tipo.endswith("-geral"):
            return pai
        fim = sec.url.rstrip("/").split("/")[-1]
        return f"{pai}:{'v' + fim if sec.tipo == 'volume' else fim}"
    sets = {}
    for sec in SECOES_LISTA:
        if not sec.artigos:
            continue
        pai = prefixo[sec.tipo]
        sets.setdefault(pai, nomes_pai[pai])
        if not sec.tipo.endswith("-geral"):
            sets[spec(sec)] = sec.titulo
    registros = []
    for a in artigos:
        ids = [f"{SITE_URL}{a.url}"] + ([f"https://doi.org/{a.doi}"] if a.doi else [])
        fonte = f"{REVISTA}; v. {a.volume}" + (f", n. {a.numero}" if a.numero else "") + f" ({a.data.year}); ISSN {ISSN}"
        registros.append({
            "id": a.slug,
            "datestamp": (a.atualizado or a.data_iso)[:10],
            "sets": sorted({spec(s) for s in a.secoes} | {prefixo[s.tipo] for s in a.secoes}),
            "title": a.titulo,
            "creators": a.autores,
            "subjects": list(dict.fromkeys(a.palavras + [s.nome for s in a.secoes if s.tipo in ("area", "unip", "unigrande", "tema")])),
            "description": getattr(a, "resumo_completo", ""),
            "date": str(a.data.year) if a.so_ano else a.data.strftime("%Y-%m-%d"),
            "identifiers": ids,
            "pdf": f"{SITE_URL}{a.url}{a.pdf_nome}" if a.pdf_local else "",
            "source": fonte,
            "doi": a.doi,
        })
    dados = {
        "repositoryName": REVISTA, "baseURL": f"{SITE_URL}/oai", "adminEmail": EMAIL,
        "dominio": OAI_DOMINIO, "publisher": EDITORA, "issn": ISSN,
        "license": LICENCA_URL, "licenseName": LICENCA_NOME,
        "earliest": min((r["datestamp"] for r in registros), default="2023-01-01"),
        "sets": [{"spec": k, "name": v} for k, v in sorted(sets.items())],
        "records": registros,
    }
    (SAIDA / "oai-dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


def gerar_redirects(artigos, paginas):
    regras, vistos = [], set()

    def add(origem, destino):
        if origem in vistos or origem.rstrip("/") == destino.rstrip("/") or not origem.startswith("/"):
            return
        if re.search(r"\s", origem):
            origem = quote(origem, safe="/%")
        vistos.add(origem)
        regras.append(f"{origem} {destino} 301")

    todos = artigos
    artigos = [a for a in artigos if a.arquivo_antigo]  # só os que vieram do Blogger têm endereço antigo
    for a in todos:  # endereço anterior /artigos/nome/ (usado no teste em .pages.dev)
        add(f"/artigos/{a.slug}/", a.url)
    for a in artigos:
        add(a.arquivo_antigo, a.url)
        if a.caminho_ficha:
            add(a.caminho_ficha, a.url)
    for p in paginas:
        add(p["arquivo"], f"/p/{p['slug']}/")
    for s in SECOES_LISTA:
        for l in s.labels:
            add("/search/label/" + quote(l, safe=""), s.url)
            if quote(l, safe="") != l and " " not in l:
                add("/search/label/" + l, s.url)
    reservados = {"/artigos", "/area", "/volume", "/volumes", "/unigrande", "/unip-imperatriz", "/busca", "/p",
                  "/tema", "/instituicoes", "/assets"}
    for a in artigos:  # endereços curtos que o tema antigo mostrava (ex.: /20361213)
        curto = "/" + a.arquivo_antigo.rstrip("/").split("/")[-1].replace(".html", "")
        if curto not in reservados:
            add(curto, a.url)
    regras.append("/search /busca/ 301")
    regras.append("/feeds/* /feed.xml 301")
    if len(regras) > 2000:
        AVISOS.append(f"ATENÇÃO: {len(regras)} redirecionamentos (limite do Cloudflare: 2000). Os excedentes foram cortados.")
        regras = regras[:2000]
    (SAIDA / "_redirects").write_text("\n".join(regras) + "\n", encoding="utf-8")


def gerar_sitemap(artigos, paginas):
    urls = [("/", None), ("/artigos/", None), ("/volumes/", None), ("/instituicoes/", None)]
    urls += [(s.url, None) for s in SECOES_LISTA]
    urls += [(f"/p/{p['slug']}/", p["atualizado"][:10]) for p in paginas]
    urls += [(a.url, a.atualizado) for a in artigos]
    corpo = "".join(f"<url><loc>{SITE_URL}{E(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>\n"
                    for u, d in urls)
    (SAIDA / "sitemap.xml").write_text(
        f"<?xml version='1.0' encoding='UTF-8'?>\n<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>\n{corpo}</urlset>\n",
        encoding="utf-8")


def gerar_feed(artigos):
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entradas = "".join(
        f"<entry><title>{E(a.titulo)}</title><link href='{SITE_URL}{a.url}'/><id>{SITE_URL}{a.url}</id>"
        f"<updated>{a.data_iso}T00:00:00Z</updated>{''.join(f'<author><name>{E(n)}</name></author>' for n in a.autores)}"
        f"<summary>{E(a.resumo_curto)}</summary></entry>\n" for a in artigos[:50])
    (SAIDA / "feed.xml").write_text(
        f"<?xml version='1.0' encoding='utf-8'?>\n<feed xmlns='http://www.w3.org/2005/Atom'><title>{E(REVISTA)}</title>"
        f"<link href='{SITE_URL}/'/><id>{SITE_URL}/</id><updated>{agora}</updated>\n{entradas}</feed>\n", encoding="utf-8")


BUSCA_HTML = """<h1 class='volume-title'>Busca</h1>
<div id='resultado-busca'><div class='vazio'>Carregando…</div></div>
<noscript><div class='vazio'>A busca precisa de JavaScript. Veja <a href='/artigos/'>todos os artigos</a>.</div></noscript>
<script>
(function(){
  function semAcento(s){return (s||'').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();}
  function esc(s){return (s||'').replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  var q = new URLSearchParams(location.search).get('q') || '';
  var campo = document.querySelector('.search-bar input'); if (campo) campo.value = q;
  var alvo = document.getElementById('resultado-busca');
  if (!q.trim()) { alvo.innerHTML = "<div class='vazio'>Digite um termo para pesquisar.</div>"; return; }
  fetch('/busca/indice.json').then(function(r){return r.json();}).then(function(dados){
    var termos = semAcento(q).split(/\\s+/).filter(Boolean);
    var achados = dados.filter(function(d){
      var txt = semAcento([d.t,d.a,d.r,d.s,d.k].join(' '));
      return termos.every(function(t){return txt.indexOf(t) !== -1;});
    });
    if (!achados.length) { alvo.innerHTML = "<div class='vazio'>Nenhum artigo encontrado para <strong>"+esc(q)+"</strong>.</div>"; return; }
    alvo.innerHTML = "<p style='margin-bottom:20px;color:#737373'>"+achados.length+" resultado(s) para <strong>"+esc(q)+"</strong></p><div class='lista-artigos uma-coluna'>" +
      achados.map(function(d){return "<article class='article-card'><span class='label-tag'>"+esc(d.s)+"</span><h2><a href='"+d.u+"'>"+esc(d.t)+"</a></h2><div class='meta-info'>"+esc(d.a)+"</div><div class='summary-text'>"+esc(d.r)+"</div><a class='pdf-button' href='"+d.u+"'>RESUMO E TEXTO COMPLETO</a></article>";}).join('') + "</div>";
  });
})();
</script>"""

if __name__ == "__main__":
    construir()
