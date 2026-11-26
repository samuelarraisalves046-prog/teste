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

## Publicar artigo novo depois

Escolha uma das opções:

- **Simples**: publique no Blogger como sempre (com as metas `citation_` e o link do
  Zenodo), faça um novo backup (Takeout ou Configurações → Fazer backup) e substitua o `blog.xml` em `conteudo/` no GitHub. O site
  é atualizado sozinho em poucos minutos, e o PDF novo é baixado automaticamente.
- **Direto**: coloque o PDF em `pdfs/`. O site lê o mesmo backup.

## O que conferir no relatorio.txt

- **Sem autor**: o Google Acadêmico exige título, autor e ano. Adicione
  `<meta name="citation_author" content="Nome Completo">` no post do Blogger e gere de novo.
- **Sem PDF local**: o artigo ainda aparece, com o texto em HTML, mas o PDF no
  próprio site ajuda muito.
- **PDF acima de 5 MB**: o Google Acadêmico ignora o arquivo. Comprima o PDF.
