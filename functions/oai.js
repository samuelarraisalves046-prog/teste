// Endpoint OAI-PMH 2.0 da Revista MultiAcadêmica  →  https://www.revistamultiacademica.com.br/oai
// Permite que agregadores acadêmicos (BASE, OpenAIRE, CORE, LA Referencia, Google Scholar...)
// colham os metadados automaticamente. Lê /oai-dados.json, gerado pelo build.py.
// Formato de metadados: oai_dc (Dublin Core) com vocabulário info:eu-repo (diretrizes OpenAIRE).

const POR_LOTE = 50;
const VERBOS = {
  Identify: { obrig: [], opc: [] },
  ListMetadataFormats: { obrig: [], opc: ["identifier"] },
  ListSets: { obrig: [], opc: [], token: true },
  GetRecord: { obrig: ["identifier", "metadataPrefix"], opc: [] },
  ListIdentifiers: { obrig: ["metadataPrefix"], opc: ["from", "until", "set"], token: true },
  ListRecords: { obrig: ["metadataPrefix"], opc: ["from", "until", "set"], token: true },
};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" }[c]))
  .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "");

const agora = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");

function b64e(obj) {
  const bytes = new TextEncoder().encode(JSON.stringify(obj));
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function b64d(txt) {
  const bin = atob(txt.replace(/-/g, "+").replace(/_/g, "/"));
  return JSON.parse(new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0))));
}

function resposta(dados, pedidoXml, corpo) {
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/ http://www.openarchives.org/OAI/2.0/OAI-PMH.xsd">
<responseDate>${agora()}</responseDate>
${pedidoXml}
${corpo}
</OAI-PMH>`;
  return new Response(xml, {
    headers: { "Content-Type": "text/xml; charset=utf-8", "Cache-Control": "public, max-age=600" },
  });
}

const erro = (codigo, msg) => `<error code="${codigo}">${esc(msg)}</error>`;

const dataValida = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d) && !isNaN(Date.parse(d + "T00:00:00Z"));

function identificador(dados, r) {
  return `oai:${dados.dominio}:${r.id}`;
}

function cabecalho(dados, r) {
  return `<header><identifier>${esc(identificador(dados, r))}</identifier><datestamp>${esc(r.datestamp)}</datestamp>${
    r.sets.map((s) => `<setSpec>${esc(s)}</setSpec>`).join("")}</header>`;
}

function dublinCore(dados, r) {
  const dc = (tag, v) => (v ? `<dc:${tag}>${esc(v)}</dc:${tag}>` : "");
  return `<metadata><oai_dc:dc xmlns:oai_dc="http://www.openarchives.org/OAI/2.0/oai_dc/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/oai_dc/ http://www.openarchives.org/OAI/2.0/oai_dc.xsd">${
    dc("title", r.title)}${
    r.creators.map((c) => dc("creator", c)).join("")}${
    r.subjects.map((s) => dc("subject", s)).join("")}${
    dc("description", r.description)}${
    dc("publisher", dados.publisher)}${
    dc("date", r.date)}${
    dc("type", "info:eu-repo/semantics/article")}${
    dc("type", "info:eu-repo/semantics/publishedVersion")}${
    dc("format", r.pdf ? "application/pdf" : "text/html")}${
    r.identifiers.map((i) => dc("identifier", i)).join("")}${
    dc("source", r.source)}${
    dc("source", `ISSN ${dados.issn}`)}${
    dc("language", "por")}${
    r.pdf ? dc("relation", r.pdf) : ""}${
    dc("rights", "info:eu-repo/semantics/openAccess")}${
    dc("rights", dados.license)}</oai_dc:dc></metadata>`;
}

async function lerParametros(request) {
  const url = new URL(request.url);
  let pares = [...url.searchParams.entries()];
  if (request.method === "POST") {
    const tipo = request.headers.get("content-type") || "";
    if (tipo.includes("application/x-www-form-urlencoded")) {
      pares = pares.concat([...new URLSearchParams(await request.text()).entries()]);
    }
  }
  return pares;
}

export async function onRequest({ request, env }) {
  if (!["GET", "POST", "HEAD"].includes(request.method)) {
    return new Response("Método não suportado", { status: 405, headers: { Allow: "GET, POST" } });
  }
  const dadosResp = await env.ASSETS.fetch(new URL("/oai-dados.json", request.url));
  const dados = await dadosResp.json();
  const pares = await lerParametros(request);
  const base = dados.baseURL;
  const pedidoSimples = `<request>${esc(base)}</request>`;

  // argumentos repetidos são proibidos
  const p = {};
  for (const [k, v] of pares) {
    if (k in p) return resposta(dados, pedidoSimples, erro("badArgument", `Argumento repetido: ${k}`));
    p[k] = v;
  }
  const verbo = p.verb;
  if (!verbo || !VERBOS[verbo]) {
    return resposta(dados, pedidoSimples, erro("badVerb", verbo ? `Verbo inválido: ${verbo}` : "Informe o argumento verb."));
  }
  const regra = VERBOS[verbo];
  const args = Object.keys(p).filter((k) => k !== "verb");
  let pedidoXml = `<request verb="${esc(verbo)}"${args.map((k) => ` ${esc(k)}="${esc(p[k])}"`).join("")}>${esc(base)}</request>`;
  const falha = (codigo, msg, simples = false) => resposta(dados, simples ? pedidoSimples : pedidoXml, erro(codigo, msg));

  // validação de argumentos
  if (regra.token && "resumptionToken" in p) {
    if (args.length > 1) return falha("badArgument", "resumptionToken deve ser o único argumento.", true);
  } else {
    for (const k of args) {
      if (!regra.obrig.includes(k) && !regra.opc.includes(k)) return falha("badArgument", `Argumento não permitido: ${k}`, true);
    }
    for (const k of regra.obrig) {
      if (!(k in p)) return falha("badArgument", `Argumento obrigatório ausente: ${k}`, true);
    }
  }

  const porId = (ident) => dados.records.find((r) => identificador(dados, r) === ident);

  if (verbo === "Identify") {
    return resposta(dados, pedidoXml, `<Identify>
<repositoryName>${esc(dados.repositoryName)}</repositoryName>
<baseURL>${esc(base)}</baseURL>
<protocolVersion>2.0</protocolVersion>
<adminEmail>${esc(dados.adminEmail)}</adminEmail>
<earliestDatestamp>${esc(dados.earliest)}</earliestDatestamp>
<deletedRecord>no</deletedRecord>
<granularity>YYYY-MM-DD</granularity>
<description><oai-identifier xmlns="http://www.openarchives.org/OAI/2.0/oai-identifier" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://www.openarchives.org/OAI/2.0/oai-identifier http://www.openarchives.org/OAI/2.0/oai-identifier.xsd"><scheme>oai</scheme><repositoryIdentifier>${esc(dados.dominio)}</repositoryIdentifier><delimiter>:</delimiter><sampleIdentifier>oai:${esc(dados.dominio)}:${esc(dados.records[0]?.id || "artigo")}</sampleIdentifier></oai-identifier></description>
</Identify>`);
  }

  if (verbo === "ListMetadataFormats") {
    if (p.identifier && !porId(p.identifier)) return falha("idDoesNotExist", "Identificador não encontrado.");
    return resposta(dados, pedidoXml, `<ListMetadataFormats><metadataFormat><metadataPrefix>oai_dc</metadataPrefix><schema>http://www.openarchives.org/OAI/2.0/oai_dc.xsd</schema><metadataNamespace>http://www.openarchives.org/OAI/2.0/oai_dc/</metadataNamespace></metadataFormat></ListMetadataFormats>`);
  }

  if (verbo === "ListSets") {
    if (p.resumptionToken) return falha("badResumptionToken", "Token inválido ou expirado.");
    return resposta(dados, pedidoXml, `<ListSets>${dados.sets.map((s) =>
      `<set><setSpec>${esc(s.spec)}</setSpec><setName>${esc(s.name)}</setName></set>`).join("")}</ListSets>`);
  }

  if (verbo === "GetRecord") {
    if (p.metadataPrefix !== "oai_dc") return falha("cannotDisseminateFormat", "Formato disponível: oai_dc.");
    const r = porId(p.identifier);
    if (!r) return falha("idDoesNotExist", "Identificador não encontrado.");
    return resposta(dados, pedidoXml, `<GetRecord><record>${cabecalho(dados, r)}${dublinCore(dados, r)}</record></GetRecord>`);
  }

  // ListIdentifiers / ListRecords
  let q;
  if (p.resumptionToken) {
    try {
      q = b64d(p.resumptionToken);
      if (typeof q.o !== "number") throw new Error();
    } catch {
      return falha("badResumptionToken", "Token inválido ou expirado.");
    }
  } else {
    q = { m: p.metadataPrefix, f: p.from || "", u: p.until || "", s: p.set || "", o: 0 };
  }
  if (q.m !== "oai_dc") return falha("cannotDisseminateFormat", "Formato disponível: oai_dc.");
  for (const d of [q.f, q.u]) {
    if (d && !dataValida(d)) return falha("badArgument", "Datas devem estar no formato YYYY-MM-DD.");
  }
  if (q.f && q.u && q.f > q.u) return falha("badArgument", "from não pode ser maior que until.");
  if (q.s && !dados.sets.some((s) => s.spec === q.s)) return falha("noRecordsMatch", "Conjunto (set) inexistente.");

  const lista = dados.records
    .filter((r) => (!q.f || r.datestamp >= q.f) && (!q.u || r.datestamp <= q.u))
    .filter((r) => !q.s || r.sets.some((s) => s === q.s || s.startsWith(q.s + ":")))
    .sort((a, b) => (a.datestamp + a.id).localeCompare(b.datestamp + b.id));
  if (!lista.length) return falha("noRecordsMatch", "Nenhum registro corresponde aos critérios.");
  if (q.o >= lista.length) return falha("badResumptionToken", "Token inválido ou expirado.");

  const lote = lista.slice(q.o, q.o + POR_LOTE);
  const prox = q.o + POR_LOTE;
  let token = "";
  if (prox < lista.length) {
    token = `<resumptionToken completeListSize="${lista.length}" cursor="${q.o}">${b64e({ ...q, o: prox })}</resumptionToken>`;
  } else if (q.o > 0) {
    token = `<resumptionToken completeListSize="${lista.length}" cursor="${q.o}"/>`;
  }
  const itens = verbo === "ListIdentifiers"
    ? lote.map((r) => cabecalho(dados, r)).join("\n")
    : lote.map((r) => `<record>${cabecalho(dados, r)}${dublinCore(dados, r)}</record>`).join("\n");
  return resposta(dados, pedidoXml, `<${verbo}>\n${itens}\n${token}</${verbo}>`);
}
