# Revista MultiAcadêmica — site novo (Cloudflare Pages)

Este projeto transforma o backup do Blogger num site preparado para o Google Acadêmico:

- cada artigo tem endereço próprio (`/artigos/nome-do-artigo/`);
- as fichas `citation_` ficam gravadas no `<head>`, sem JavaScript;
- o PDF fica **na mesma pasta** da página do artigo;
- há páginas por volume, área, universidade e ano;
- os endereços antigos do Blogger redirecionam (301) para os novos;
- `sitemap.xml` e `robots.txt` já vêm prontos.

## Pastas

| Pasta / arquivo | O que é |
|---|---|
| `conteudo/` | backup do Blogger (já incluído: `blog.xml`). No Google Takeout ele se chama `feed.atom`, em `Blogger/Blogs/Revista MultiAcadêmica…/` |
| `pdfs/` | PDFs dos artigos (`nome-do-artigo.pdf`), baixados automaticamente do Zenodo |
| `static/` | visual do site (CSS e JS) |
| `build.py` | gera o site em `public/` |
| `baixar_pdfs.py` | baixa os PDFs do Zenodo |
| `relatorio.txt` | criado a cada geração: lista artigos sem PDF, sem autor etc. |

## Publicar (uma vez só, cerca de 20 minutos)

1. **GitHub**: crie uma conta gratuita em github.com. Crie um repositório chamado
   `revista-multiacademica` e envie todos os arquivos desta pasta (botão
   "Add file → Upload files"), incluindo o backup em `conteudo/`.
2. **PDFs**: no repositório, abra a aba **Actions** e rode **"Baixar PDFs do Zenodo"**.
   Ela baixa os PDFs e os salva na pasta `pdfs/`. Isso também roda sozinho sempre
   que você envia um backup novo.
3. **Cloudflare Pages**: crie uma conta gratuita em dash.cloudflare.com. Vá em
   **Workers & Pages → Create → Pages → Connect to Git** e escolha o repositório.
   - Framework preset: **None**
   - Build command: `python3 build.py`
   - Build output directory: `public`
4. **Domínio**: no projeto do Cloudflare Pages, abra **Custom domains** e adicione
   `www.revistamultiacademica.com.br`. Depois troque o DNS do domínio seguindo o que
   o Cloudflare mostrar (o registro que hoje aponta para o Blogger, `ghs.google.com`,
   passa a apontar para o Cloudflare). No Blogger, em Configurações → Domínio
   personalizado, remova o domínio.
5. **Google Search Console**: cadastre o site e envie
   `https://www.revistamultiacademica.com.br/sitemap.xml`.

> **Não apague o blog no Blogger.** As imagens dos posts continuam hospedadas lá
> (blogger.googleusercontent.com). O blog pode ficar privado ou sem domínio.

## Publicar artigo novo (só com o DOI)

1. Publique o artigo no Zenodo, como já faz, com título, autores, data, resumo e o PDF.
2. Abra https://github.com/samuelarraisalves046-prog/teste/actions/workflows/publicar.yml
3. Clique em **Run workflow**, cole o **DOI** (ex.: `10.5281/zenodo.20361213`), escolha a **área**
   (e, se quiser, uma segunda área ou curso) e clique no botão verde **Run workflow**.
4. Em uns 5 minutos o artigo está no site, com título, autores, data, resumo, abstract,
   palavras-chave, PDF e as fichas do Google Acadêmico, tudo puxado do Zenodo.

O artigo vira um arquivo em `artigos-novos/` e o PDF fica em `uploads/`.
Se publicar de novo um DOI que já está no site, ele **atualiza** o artigo em vez de duplicar.
Para corrigir algum campo à mão, use o painel https://app.pagescms.org (opcional, precisa do `.pages.yml`).

Os 34 artigos antigos continuam vindo de `conteudo/blog.xml`. Não é preciso mexer mais no Blogger.

## O que conferir no relatorio.txt

- **Sem autor**: o Google Acadêmico exige título, autor e ano. Adicione
  `<meta name="citation_author" content="Nome Completo">` no post do Blogger e gere de novo.
- **Sem PDF local**: o artigo ainda aparece, com o texto em HTML, mas o PDF no
  próprio site ajuda muito.
- **PDF acima de 5 MB**: o Google Acadêmico ignora o arquivo. Comprima o PDF.

## Indexação (o que o site já entrega)

- **Google Acadêmico**: fichas `citation_` completas no `<head>`, PDF na mesma pasta, resumo visível,
  navegação por volume, área e ano, e `sitemap.xml`.
- **OAI-PMH** em `/oai`, no padrão `oai_dc` com vocabulário OpenAIRE (`info:eu-repo`). Teste:
  `https://www.revistamultiacademica.com.br/oai?verb=Identify`. É por ele que BASE, OpenAIRE, CORE,
  LA Referencia e outros coletam os artigos sozinhos.
- **Schema.org (JSON-LD)** `ScholarlyArticle` em cada artigo e `Periodical` na página inicial
  (Google, Semantic Scholar, Dimensions).
- **Dublin Core e PRISM** no `<head>`, **RIS e BibTeX** para baixar (Zotero, Mendeley, EndNote),
  licença CC BY 4.0 declarada e feed Atom em `/feed.xml`.

## Cadastros a fazer (depois que o domínio apontar para o site novo)

1. **Google Search Console** (search.google.com/search-console): adicione o domínio e envie `sitemap.xml`.
2. **Bing Webmaster Tools** (bing.com/webmasters): importe do Search Console. Alimenta o Bing e o Semantic Scholar.
3. **BASE** (base-search.net): "Suggest Repository", informando a URL OAI `https://www.revistamultiacademica.com.br/oai`.
4. **OpenAIRE** (provide.openaire.eu): cadastre como periódico ("Journal") com a mesma URL OAI.
5. **CORE** (core.ac.uk): "Add your repository" com a URL OAI.
6. **Diadorim / IBICT** (diadorim.ibict.br): registra a política de acesso aberto de revistas brasileiras.
7. **DOAJ** (doaj.org) e **Latindex** (latindex.org): exigem políticas editoriais publicadas no site
   (revisão por pares, licença, ética, periodicidade, sem taxas ou com taxas declaradas). Revise as páginas
   "Sobre a Revista" e "Revisão por Pares" antes de pedir a inclusão.

O Google Acadêmico não tem formulário de cadastro: ele encontra o site sozinho, o que costuma levar semanas.
