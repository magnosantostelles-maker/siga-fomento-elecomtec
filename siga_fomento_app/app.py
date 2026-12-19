from flask import Flask, render_template, request, jsonify, send_file
import requests, sqlite3, os, csv, io, threading, re, unicodedata, json
from bs4 import BeautifulSoup
from datetime import datetime, date
from difflib import SequenceMatcher
from urllib.parse import urljoin, urlparse

BASE=os.path.dirname(os.path.abspath(__file__))
DB=os.path.join(BASE,'data','siga_fomento.db')
os.makedirs(os.path.dirname(DB),exist_ok=True)
app=Flask(__name__)
APP_VERSION='5.8.0'
APP_RELEASE='2026-12-19 | PWA para iPhone e instalação na tela inicial'

SOURCES=[
 {'name':'EMBRAPII – Chamadas públicas','url':'https://embrapii.org.br/chamadas-publicas/','kind':'Federal | inovação industrial'},
 {'name':'EMBRAPII + Sebrae – Apoio à inovação','url':'https://embrapii.org.br/sebrae/','kind':'Federal | apoio contínuo a MPMEs'},
 {'name':'BNDES – Conexões: chamadas e editais','url':'https://conexoes.bndes.gov.br/chamadas-e-editais','kind':'Federal | seleção de projetos e parceiros'},
 {'name':'CNPq – Chamadas abertas','url':'https://www.gov.br/cnpq/pt-br/chamadas/Busca_abertas','kind':'Federal | ciência e pesquisa'},
 {'name':'CAPES – Editais','url':'https://www.gov.br/capes/pt-br/assuntos/editais-e-resultados-capes/','kind':'Federal | educação e pesquisa'},
 {'name':'Sebrae RJ – Editais e oportunidades','url':'https://sites.rj.sebrae.com.br/clickfinancas/conteudos-digitais/boletim-de-oportunidades/editais?layout=default','kind':'Nacional/RJ | pequenos negócios'},
 {'name':'CONFAP – Chamadas públicas','url':'https://confap.org.br/','kind':'Nacional | cooperação entre fundações estaduais'},
 {'name':'FAPERJ – Editais e chamadas','url':'https://www.faperj.br/?id=28.5.7','kind':'RJ | fundação estadual'},
 {'name':'FAPERJ – Calendário de auxílios e bolsas','url':'https://www.faperj.br/?id=46.5.9','kind':'RJ | calendário de fomento'},
 {'name':'FAPESP – Oportunidades','url':'https://fapesp.br/oportunidades','kind':'SP | fundação estadual'},
 {'name':'FAPEMIG – Chamadas e editais','url':'https://fapemig.br/oportunidades/chamadas-e-editais','kind':'MG | fundação estadual'},
 {'name':'FAPERGS – Editais abertos','url':'https://fapergs.rs.gov.br/abertos','kind':'RS | fundação estadual'},
 {'name':'FAPERGS – Chamadas e editais','url':'https://fapergs.rs.gov.br/chamadas-e-editais','kind':'RS | fundação estadual'},
 {'name':'FAPESC – Editais e chamadas','url':'https://fapesc.sc.gov.br/chamadas-em-andamento/','kind':'SC | fundação estadual'},
 {'name':'Fundação Araucária – Chamadas públicas','url':'https://www.fappr.pr.gov.br/Programas-Abertos','kind':'PR | fundação estadual'},
 {'name':'FAPESB – Editais','url':'https://www.ba.gov.br/fapesb/editais','kind':'BA | fundação estadual'},
 {'name':'FACEPE – Editais e chamadas','url':'https://www2.facepe.br/editais/','kind':'PE | fundação estadual'},
 {'name':'Transferegov.br – Programas e oportunidades','url':'https://www.gov.br/transferegov/pt-br/ferramentas-gestao/dados-abertos','kind':'Federal | transferências e convênios'},
 {'name':'MCTI – Plataforma de Apoio ao Pesquisador (PAP)','url':'https://pap.mcti.gov.br/','kind':'Federal | agregador de editais'},
 {'name':'IPEA – Mapa das OSCs / base de dados','url':'https://mapaosc.ipea.gov.br/base-dados','kind':'Federal | dados de organizações e projetos'},
 {'name':'Prosas – Central de Editais','url':'https://produtos.prosas.com.br/editais','kind':'Privada | editais de impacto social'},
 {'name':'Prosperas – fonte a validar','url':'https://prosperas.com.br/','kind':'Plataforma informada pelo usuário | endereço a validar'},
 {'name':'Bússola Social – Bússola Editais','url':'https://www.bussolasocial.com.br/bussola-editais','kind':'Privada | editais para OSCs'},
 {'name':'ABCR – Associação Brasileira de Captadores de Recursos','url':'https://abcr.org.br/','kind':'Sociedade civil | oportunidades e captação'},
 {'name':'ANP – Pesquisa, Desenvolvimento e Inovação','url':'https://www.gov.br/anp/pt-br/assuntos/tecnologia-meio-ambiente/pesquisa-desenvolvimento-inovacao','kind':'Federal | PD&I em petróleo, gás e energia'},
 {'name':'ANEEL – Oportunidades PDI','url':'https://www.gov.br/aneel/pt-br/assuntos/programa-de-pesquisa-desenvolvimento-e-inovacao/oportunidades-pdi','kind':'Federal | PD&I do setor elétrico'},
 {'name':'ANEEL – Chamadas públicas de eficiência energética','url':'https://www.gov.br/aneel/pt-br/assuntos/programa-de-eficiencia-energetica/chamadas-publicas','kind':'Federal | eficiência energética'},
 {'name':'MCTI – Lei do Bem','url':'https://mlcti.mcti.gov.br/','kind':'Federal | portal do Marco Legal de CT&I e incentivos'},
 {'name':'MCTI – Lei de Informática','url':'https://mlcti.mcti.gov.br/','kind':'Federal | portal do Marco Legal de CT&I e incentivos'},
 {'name':'Programa MOVER','url':'https://www.gov.br/mdic/pt-br/assuntos/sdic/setor-automotivo/programa-mover','kind':'Federal | incentivo e inovação automotiva'},
 {'name':'FINEP – Oportunidades','url':'https://www.finep.gov.br/oportunidades','kind':'Federal | linhas, programas e modalidades'},
 {'name':'FINEP – Chamadas públicas','url':'https://www.finep.gov.br/chamadas-publicas?situacao=aberta','kind':'Federal | chamadas públicas'},
 {'name':'FINEP – Chamada reciclagem (referência)','url':'https://www.finep.gov.br/e/chamada-publica/222684/1336861','kind':'Federal | chamada pública específica'},
]
HEADERS={'User-Agent':'Mozilla/5.0 (compatible; SIGAFomento/4.0; +https://elecomtec.com.br)'}
NONREF=['não reembolsável','nao reembolsavel','subvenção econômica','subvencao economica','subvenção','subvencao','recursos não reembolsáveis','recursos nao reembolsaveis','apoio financeiro não reembolsável','apoio financeiro nao reembolsavel','auxílio financeiro','auxilio financeiro','concessão de recursos','concessao de recursos']
REF=['financiamento reembolsável','financiamento reembolsavel','crédito','credito','empréstimo','emprestimo','taxa de juros']
MONTHS={'janeiro':1,'fevereiro':2,'março':3,'marco':3,'abril':4,'maio':5,'junho':6,'julho':7,'agosto':8,'setembro':9,'outubro':10,'novembro':11,'dezembro':12}

def norm(s): return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()).strip()
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.execute('''CREATE TABLE IF NOT EXISTS opportunities(
 id INTEGER PRIMARY KEY, source TEXT, title TEXT, url TEXT UNIQUE, snippet TEXT,
 classification TEXT, status TEXT, score INTEGER, checked_at TEXT, manual INTEGER DEFAULT 0,
 deadline TEXT, status_reason TEXT, saved INTEGER DEFAULT 0, stage TEXT DEFAULT 'Não analisada',
 notes TEXT DEFAULT '', updated_at TEXT, published_at TEXT, first_seen_at TEXT)''')
 c.execute('''CREATE TABLE IF NOT EXISTS edital_documents(id INTEGER PRIMARY KEY, opportunity_id INTEGER UNIQUE, document_url TEXT, content TEXT, page_map TEXT, fetched_at TEXT, fetch_status TEXT, fetch_message TEXT)''')
 c.execute('''CREATE TABLE IF NOT EXISTS checks(id INTEGER PRIMARY KEY, source TEXT, checked_at TEXT, count INTEGER, status TEXT, message TEXT)''')
 cols={r['name'] for r in c.execute('PRAGMA table_info(opportunities)').fetchall()}
 migrations={'deadline':'TEXT','status_reason':'TEXT','saved':'INTEGER DEFAULT 0','stage':"TEXT DEFAULT 'Não analisada'",'notes':"TEXT DEFAULT ''",'updated_at':'TEXT','published_at':'TEXT','first_seen_at':'TEXT'}
 for col,typ in migrations.items():
  if col not in cols: c.execute(f'ALTER TABLE opportunities ADD COLUMN {col} {typ}')
 c.execute('UPDATE opportunities SET first_seen_at=COALESCE(first_seen_at,checked_at) WHERE first_seen_at IS NULL')
 c.commit(); return c

def classify(text):
 t=norm(text)
 if any(norm(x) in t for x in NONREF): return 'Não reembolsável (indício)',75
 if any(norm(x) in t for x in REF): return 'Reembolsável / crédito (indício)',55
 return 'Modalidade a confirmar',25

def parse_deadline(text):
 t=norm(text)
 for m in re.finditer(r'(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](20\d{2})(?!\d)',t):
  try:
   d=date(int(m.group(3)),int(m.group(2)),int(m.group(1)))
   if date(2020,1,1)<=d<=date(2035,12,31): return d
  except ValueError: pass
 for m in re.finditer(r'(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(20\d{2})',t):
  try:
   if m.group(2) in MONTHS: return date(int(m.group(3)),MONTHS[m.group(2)],int(m.group(1)))
  except ValueError: pass
 return None

def classify_status(text):
 t=norm(text); today=date.today()
 if any(x in t for x in ['fluxo continuo','submissao em fluxo','recebimento continuo de propostas']): return 'Fluxo contínuo',None,'A fonte menciona fluxo contínuo; confirme condições no edital.'
 deadline=None
 for m in re.finditer(r'(?:prazo.{0,55}|submiss.{0,55}|inscri.{0,55}|envio.{0,55}|propostas.{0,55})(.{0,120})',t):
  d=parse_deadline(m.group(0))
  if d and (deadline is None or d>deadline): deadline=d
 if deadline: return ('Aberta' if deadline>=today else 'Encerrada'),deadline.isoformat(),'Prazo identificado no texto capturado; validar no edital oficial.'
 if any(x in t for x in ['inscricoes abertas','inscricao aberta','submissao aberta','recebendo propostas','aberta para submissao','recebimento de propostas aberto']): return 'Aberta – confirmar prazo',None,'A fonte indica abertura, mas o prazo não foi extraído.'
 if any(x in t for x in ['encerrada','prazo encerrado','inscricoes encerradas','inscricao encerrada','submissao encerrada','resultado final publicado']): return 'Encerrada',None,'A fonte indica encerramento.'
 return 'Situação não confirmada',None,'A coleta não comprovou se as inscrições estão abertas.'

def infer_tags(text):
 t=norm(text)
 groups={
  'tipo': [('Não reembolsável',['nao reembolsavel','subvencao','fndct']),('Reembolsável',['reembolsavel','credito','emprestimo','financiamento']),('Investimento',['investimento','participacao societaria']),('Bolsas',['bolsa','pesquisador']),('Apoio institucional',['apoio institucional','infraestrutura'])],
  'publico': [('Empresa',['empresa','cnpj','empresarial']),('Startup',['startup','empresa nascente']),('Cooperativa',['cooperativa']),('ICT / Universidade',['ict','universidade','instituicao cientifica']),('Pesquisador',['pesquisador','pesquisa']),('Município / Governo',['municipio','prefeitura','ente publico']),('Produtor rural',['produtor rural','agricultura familiar'])],
  'regiao': [('Norte',['norte','amazonas','para','acre','rondonia','roraima','amapa','tocantins']),('Nordeste',['nordeste','bahia','ceara','pernambuco','maranhao','piaui','sergipe','alagoas','paraiba','rio grande do norte']),('Centro-Oeste',['centro-oeste','goias','mato grosso','mato grosso do sul','distrito federal']),('Sudeste',['sudeste','sao paulo','rio de janeiro','minas gerais','espirito santo']),('Sul',['sul','parana','santa catarina','rio grande do sul']),('Nacional',['todo o brasil','nacional','abrangencia nacional'])],
  'tema': [('Agricultura',['agricultura','agro','rural','agronegocio']),('Saúde',['saude','hospital','biotecnologia']),('Educação',['educacao','escola','universidade']),('Meio ambiente',['meio ambiente','reciclagem','residuos','sustentabilidade','economia circular']),('Energia',['energia','solar','eolica','hidrogenio']),('Indústria',['industria','industrial','manufatura']),('Tecnologia',['tecnologia','inteligencia artificial','software','digital']),('Cultura',['cultura','audiovisual','patrimonio']),('Mobilidade e cidades',['mobilidade','cidade inteligente','transporte']),('Defesa',['defesa','aeroespacial'])],
  'porte': [('MEI',['mei','microempreendedor individual']),('Microempresa',['microempresa','micro empresa']),('Pequena empresa',['pequena empresa','empresa de pequeno porte','epp']),('Média empresa',['media empresa']),('Grande empresa',['grande empresa'])],
  'estado': [('RJ',['rio de janeiro','estado do rio']),('SP',['sao paulo']),('MG',['minas gerais']),('ES',['espirito santo']),('PR',['parana']),('SC',['santa catarina']),('RS',['rio grande do sul']),('BA',['bahia']),('PE',['pernambuco']),('CE',['ceara']),('GO',['goias']),('DF',['distrito federal']),('AM',['amazonas']),('PA',['para'])],
  'execucao': [('Nacional',['todo territorio nacional','todo o brasil','abrangencia nacional']),('Regional',['regional','regiao']),('Estadual',['estadual','estado']),('Municipal',['municipal','municipio'])],
  'ict': [('Exige ICT',['ict','instituicao cientifica e tecnologica','instituicao de ciencia e tecnologia']),('Permite ICT',['universidade','instituto federal','instituicao de pesquisa'])],
  'contrapartida': [('Com contrapartida',['contrapartida obrigatoria','contrapartida financeira','contrapartida economica']),('Sem contrapartida indicada',['sem contrapartida','nao exige contrapartida'])],
  'cooperacao': [('Exige cooperação',['cooperacao obrigatoria','em parceria com','consorcio','rede de pesquisa']),('Parceria opcional / citada',['parceria','cooperacao'])],
  'maturidade': [('Pesquisa básica',['pesquisa basica','pesquisa fundamental']),('Desenvolvimento / protótipo',['desenvolvimento experimental','prototipo','prova de conceito']),('Demonstração / piloto',['projeto piloto','demonstracao','planta piloto']),('Escala / mercado',['escalonamento','comercializacao','industrializacao'])],
  'finalidade': [('Pesquisa e desenvolvimento',['pesquisa e desenvolvimento','p&d','desenvolvimento tecnologico']),('Inovação empresarial',['inovacao empresarial','inovacao nas empresas']),('Infraestrutura',['infraestrutura','modernizacao de laboratorio']),('Sustentabilidade',['sustentabilidade','descarbonizacao','economia circular']),('Capacitação',['capacitacao','formacao profissional'])],
  'participacao': [('Individual',['proponente individual','empresa individual']),('Em rede / consórcio',['consorcio','em rede','rede de cooperacao']),('Parceria empresa-ICT',['empresa e ict','empresa-ict','parceria com ict'])]
 }
 out={}
 for group,items in groups.items(): out[group]=[label for label,words in items if any(norm(w) in t for w in words)]
 return out

def parse_publication_date(text):
    """Extrai datas explícitas próximas a rótulos de publicação/lançamento; não usa prazo final."""
    raw=' '.join((text or '').split())
    patterns=[
      r'(?:publicad[oa]|publicação|publicado em|lançamento|lancamento|data do edital|data de divulgação|divulgado em)\s*[:\-–]?\s*(\d{1,2}[./-]\d{1,2}[./-]20\d{2})',
      r'(?:publicad[oa]|publicação|publicado em|lançamento|lancamento|data do edital|data de divulgação|divulgado em)\s*[:\-–]?\s*(\d{1,2}\s+de\s+[A-Za-zçÇãÃéÉ]+\s+de\s+20\d{2})'
    ]
    for pat in patterns:
      m=re.search(pat,raw,re.I)
      if m:
        d=parse_deadline(m.group(1))
        if d: return d.isoformat()
    return None

def make_record(src, title, url, snippet):
 title=' '.join((title or '').split())[:250]
 snippet=' '.join((snippet or '').split())[:3500]
 key=url.split('#')[0]
 if len(title)<5 or not key.startswith(('http://','https://')): return None
 whole=title+' '+snippet
 cl,score=classify(whole); status,deadline,reason=classify_status(whole)
 return {'source':src['name'],'title':title,'url':key,'snippet':snippet,'classification':cl,'status':status,'score':score,'deadline':deadline,'status_reason':reason,'published_at':parse_publication_date(whole)}

def extract_faperj(src, soup):
 found=[]; seen=set(); seen_titles=set()
 # A FAPERJ publica a lista anual em uma única página; capturamos links de editais,
 # chamadas e programas, inclusive PDFs, com o texto contextual próximo.
 for a in soup.find_all('a',href=True):
  title=' '.join(a.get_text(' ',strip=True).split())
  href=urljoin(src['url'],a['href'])
  context=[]; node=a
  for _ in range(5):
   if node is None: break
   txt=' '.join(node.get_text(' ',strip=True).split())
   if 60<=len(txt)<=3500: context.append(txt)
   node=node.parent
  snippet=min(context,key=len) if context else title
  hay=norm(title+' '+snippet)
  if not any(k in hay for k in ['edital','chamada','programa','auxilio','bolsa','coopera']): continue
  if 'faperj.br' not in urlparse(href).netloc and urlparse(href).netloc: continue
  title_key=norm(title)
  if href in seen or (title_key and title_key in seen_titles): continue
  seen.add(href); seen_titles.add(title_key)
  rec=make_record(src,title or snippet[:180],href,snippet)
  if rec: found.append(rec)
 # Quando o título do edital é texto sem link, usa os blocos com a expressão Edital FAPERJ.
 for node in soup.find_all(string=re.compile(r'(?i)(edital|chamada).{0,100}(faperj|programa)|faperj.{0,30}(edital|chamada)')):
  parent=node.parent
  for _ in range(4):
   if parent is None: break
   txt=' '.join(parent.get_text(' ',strip=True).split())
   if 100<=len(txt)<=2500: break
   parent=parent.parent
  if parent is None: continue
  title=' '.join(str(node).split())[:220]
  key=src['url']+'#'+str(abs(hash(txt[:300])))
  if key in seen or norm(title) in seen_titles: continue
  seen.add(key); seen_titles.add(norm(title)); rec=make_record(src,title,key,txt)
  if rec: found.append(rec)
 return found


def _add_candidate(found, seen, src, title, href, snippet=''):
 title=' '.join(str(title or '').split())
 href=urljoin(src['url'],str(href or ''))
 if len(title)<5 or not href.startswith(('http://','https://')): return
 if href in seen: return
 hay=norm(title+' '+snippet+' '+href)
 terms=['edital','chamada','oportunidade','programa','fomento','bolsa','subvencao','financiamento','inovacao','pesquisa','apoio','seleção','selecao','auxilio','projeto','pdi','pd&i','credito','crédito']
 if not any(norm(k) in hay for k in terms): return
 rec=make_record(src,title,href,' '.join(str(snippet or title).split())[:3500])
 if rec: seen.add(href); found.append(rec)

def _extract_structured_data(src, soup, found, seen):
 # JSON-LD, Next.js/Nuxt e dados estruturados frequentemente contêm os itens que o HTML visual monta via JavaScript.
 for tag in soup.find_all('script'):
  raw=tag.string or tag.get_text()
  if not raw or len(raw)>4_000_000: continue
  typ=(tag.get('type') or '').lower()
  if 'json' not in typ and not any(x in (tag.get('id') or '').lower() for x in ['__next_data__','__nuxt__','initial-state']): continue
  try: data=json.loads(raw)
  except Exception: continue
  def walk(obj):
   if isinstance(obj,dict):
    title=obj.get('name') or obj.get('title') or obj.get('headline')
    url=obj.get('url') or obj.get('href') or obj.get('link')
    desc=obj.get('description') or obj.get('text') or ''
    if title and url: _add_candidate(found,seen,src,title,url,desc)
    for v in obj.values(): walk(v)
   elif isinstance(obj,list):
    for v in obj: walk(v)
  walk(data)

def _extract_xml_feed(src, found, seen):
 # Descobre RSS/Atom/feeds oficiais declarados no cabeçalho.
 try:
  r=requests.get(src['url'],headers=HEADERS,timeout=18)
  soup=BeautifulSoup(r.text,'html.parser')
  links=[]
  for x in soup.find_all('link',href=True):
   if 'rss' in (x.get('type','')+' '+x.get('rel','')).lower() or 'atom' in (x.get('type','')+' '+x.get('rel','')).lower():
    links.append(urljoin(src['url'],x['href']))
  for feed in links[:3]:
   fr=requests.get(feed,headers=HEADERS,timeout=18); fr.raise_for_status()
   fs=BeautifulSoup(fr.content,'html.parser')
   for item in fs.find_all(['item','entry'])[:100]:
    title=item.find(['title']); link=item.find('link')
    href=(link.get('href') if link and link.has_attr('href') else link.get_text(strip=True) if link else '')
    desc=item.find(['description','summary','content'])
    _add_candidate(found,seen,src,title.get_text(' ',strip=True) if title else '',href,desc.get_text(' ',strip=True) if desc else '')
 except Exception: pass

def extract_generic(src, soup):
 found=[]; seen=set(); base=urlparse(src['url']).netloc
 _extract_structured_data(src,soup,found,seen)
 for a in soup.find_all('a',href=True):
  title=' '.join(a.get_text(' ',strip=True).split())
  href=urljoin(src['url'],a['href'])
  if href.startswith(('javascript:','#','mailto:')): continue
  host=urlparse(href).netloc
  # Aceita PDFs hospedados em CDN oficial e links externos de documentos, mas não links de navegação.
  is_pdf=href.lower().split('?')[0].endswith('.pdf')
  if host and host!=base and not host.endswith('.'+base) and not is_pdf: continue
  ancestors=[]; node=a
  for _ in range(8):
   if node is None: break
   txt=' '.join(node.get_text(' ',strip=True).split())
   if 45<=len(txt)<=4500 and (title.lower() in txt.lower() or len(ancestors)==0): ancestors.append(txt)
   node=node.parent
  snippet=min(ancestors,key=len) if ancestors else title
  if len(title)<5 and is_pdf: title=os.path.basename(urlparse(href).path).replace('_',' ').replace('-',' ')
  _add_candidate(found,seen,src,title,href,snippet)
 # Recupera também URLs que aparecem em atributos data-* usados por frameworks JS.
 for node in soup.find_all(True):
  for attr,val in node.attrs.items():
   if attr.startswith('data-') and isinstance(val,str) and val.startswith(('http://','https://')):
    title=node.get_text(' ',strip=True) or val.rsplit('/',1)[-1]
    _add_candidate(found,seen,src,title,val,title)
 return found

# URLs alternativas oficiais para páginas que mudaram de endereço ou bloqueiam a rota antiga.
SOURCE_FALLBACKS = {
 'CAPES – Editais': ['https://www.gov.br/capes/pt-br/assuntos/editais-e-resultados-capes/'],
 'CNPq – Chamadas públicas': ['https://www.gov.br/cnpq/pt-br/chamadas/Busca_abertas'],
 'Transferegov.br – Programas e oportunidades': ['https://www.gov.br/transferegov/pt-br/', 'https://api-publica.transferegov.gestao.gov.br/'],
 'Programa MOVER': ['https://www.gov.br/mdic/pt-br/assuntos/sdic/setor-automotivo/programa-mover'],
 'FACEPE – Editais e chamadas': ['https://www.facepe.br/editais/'],
 'MCTI – Lei do Bem': ['https://www.gov.br/mcti/pt-br/acompanhe-o-mcti/lei-do-bem'],
 'MCTI – Lei de Informática': ['https://www.gov.br/mcti/pt-br/acompanhe-o-mcti/lei-de-informatica'],
}
def get_source_response(src, timeout=45):
    urls=[src['url']]+SOURCE_FALLBACKS.get(src['name'],[])
    errors=[]
    for url in dict.fromkeys(urls):
        try:
            r=requests.get(url,headers=HEADERS,timeout=timeout,allow_redirects=True)
            r.raise_for_status()
            if r.url and r.url.startswith(('http://','https://')):
                return r
        except requests.RequestException as exc:
            errors.append(f'{url}: {str(exc)[:180]}')
    raise requests.RequestException(' | '.join(errors)[:700] or 'Não foi possível acessar a fonte.')

def extract_page(src):
 r=get_source_response(src,timeout=45)
 soup=BeautifulSoup(r.text,'html.parser')
 # Mantém títulos, links e textos de conteúdo; remove apenas elementos não informativos.
 for x in soup(['style','noscript','svg','nav','footer']): x.decompose()
 if 'faperj.br' in urlparse(src['url']).netloc:
  return extract_faperj(src,soup)
 found=extract_generic(src,soup)
 if not found:
  _extract_xml_feed(src,found,{x['url'] for x in found})
 # Sitemap XML can expose edital detail pages omitted from the listing markup.
 if not found:
  try:
   sm=requests.get(urljoin(src['url'],'/sitemap.xml'),headers=HEADERS,timeout=15)
   if sm.ok and ('xml' in sm.headers.get('Content-Type','') or '<urlset' in sm.text[:500]):
    xml=BeautifulSoup(sm.content,'xml')
    for loc in xml.find_all('loc')[:300]:
     href=loc.get_text(strip=True)
     if any(k in norm(href) for k in ['edital','chamada','oportunidade','fomento','bolsa','programa']):
      _add_candidate(found,{x['url'] for x in found},src,href.rstrip('/').split('/')[-1].replace('-',' '),href,href)
  except Exception: pass
 # Páginas do portal Finep: percorre links internos de detalhe de chamada, inclusive
 # rotas /e/chamada-publica/ que não aparecem na página redirecionada atual.
 if 'finep.gov.br' in urlparse(src['url']).netloc:
  candidates=[]
  for a in soup.find_all('a',href=True):
   href=urljoin(src['url'],a['href']); title=' '.join(a.get_text(' ',strip=True).split())
   if '/chamada-publica/' in href or '/chamadas-publicas/' in href:
    candidates.append((title or 'Chamada pública Finep',href))
  if '/e/chamada-publica/' in src['url']:
   candidates.append((soup.title.get_text(' ',strip=True) if soup.title else 'Chamada pública Finep',src['url']))
  for title,href in candidates:
   if href in {x['url'] for x in found}: continue
   try:
    detail=requests.get(href,headers=HEADERS,timeout=25); detail.raise_for_status()
    ds=BeautifulSoup(detail.text,'html.parser')
    for x in ds(['script','style','noscript','nav','footer']): x.decompose()
    text=' '.join(ds.get_text(' ',strip=True).split())
    rec=make_record(src,title or (ds.title.get_text(' ',strip=True) if ds.title else title),href,text[:3500])
    if rec: found.append(rec)
   except Exception: pass
 # Para a página direta de um edital, extrai também mesmo quando o portal não lista links.
 if '/e/chamada-publica/' in src['url'] and not found:
  text=' '.join(soup.get_text(' ',strip=True).split())
  title=soup.title.get_text(' ',strip=True) if soup.title else 'Chamada pública Finep'
  rec=make_record(src,title,src['url'],text[:3500])
  if rec: found.append(rec)
 return found

lock=threading.Lock()
scan_state={'running':False,'started_at':None,'finished_at':None,'results':[],'message':'Aguardando primeira consulta automática.'}
scan_state_lock=threading.Lock()
scan_thread=None

def _scan_one(src):
 try:
  rows=extract_page(src)
  state='OK' if rows else 'AVISO'
  msg=f'{len(rows)} registros identificados por HTML, dados estruturados, links de documentos ou feed.' if rows else 'A página respondeu, mas não foram encontrados registros no HTML, nos dados estruturados, nos links de documentos ou nos feeds públicos. Pode haver bloqueio, conteúdo carregado por API/JavaScript ou ausência de chamadas abertas.'
  return {'source':src['name'],'rows':rows,'status':state,'message':msg}
 except Exception as e:
  return {'source':src['name'],'rows':[],'status':'ERRO','message':'Falha ao acessar a fonte ou suas rotas alternativas: '+str(e)[:220]}

def run_scan():
 with scan_state_lock:
  if scan_state['running']:
   return scan_state.get('results',[])
  scan_state.update({'running':True,'started_at':datetime.now().astimezone().isoformat(timespec='seconds'),'message':'Consultando automaticamente todas as fontes cadastradas.'})
 totals=[]
 from concurrent.futures import ThreadPoolExecutor, as_completed
 with ThreadPoolExecutor(max_workers=8) as pool:
  futures={pool.submit(_scan_one,src):src for src in SOURCES}
  results=[f.result() for f in as_completed(futures)]
 by_name={r['source']:r for r in results}
 c=db()
 for src in SOURCES:
  result=by_name[src['name']]; now=datetime.now().astimezone().isoformat(timespec='seconds'); rows=result['rows']
  for x in rows:
   c.execute("""INSERT INTO opportunities(source,title,url,snippet,classification,status,score,checked_at,manual,deadline,status_reason,updated_at,published_at,first_seen_at)
     VALUES(?,?,?,?,?,?,?,?,0,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET source=excluded.source,title=excluded.title,snippet=excluded.snippet,classification=excluded.classification,status=excluded.status,score=excluded.score,checked_at=excluded.checked_at,deadline=excluded.deadline,status_reason=excluded.status_reason,updated_at=CASE WHEN opportunities.title<>excluded.title OR opportunities.snippet<>excluded.snippet OR opportunities.status<>excluded.status THEN excluded.updated_at ELSE opportunities.updated_at END,published_at=COALESCE(excluded.published_at,opportunities.published_at)""",
     (x['source'],x['title'],x['url'],x['snippet'],x['classification'],x['status'],x['score'],now,x['deadline'],x['status_reason'],now,x.get('published_at'),now))
  c.execute('INSERT INTO checks(source,checked_at,count,status,message) VALUES(?,?,?,?,?)',(src['name'],now,len(rows),result['status'],result['message']))
  totals.append({'source':src['name'],'status':result['status'],'count':len(rows),'message':result['message']})
 c.commit(); c.close()
 finished=datetime.now().astimezone().isoformat(timespec='seconds')
 with scan_state_lock:
  scan_state.update({'running':False,'finished_at':finished,'results':totals,'message':f'Consulta concluída: {sum(x["count"] for x in totals)} registros identificados em {len(totals)} fontes.'})
 return totals

def start_background_scan(force=False):
 c=db(); latest=c.execute('SELECT MAX(checked_at) FROM checks').fetchone()[0]; c.close()
 stale=True
 if latest and not force:
  try:
   from datetime import timedelta
   stamp=datetime.fromisoformat(latest)
   if datetime.now(stamp.tzinfo)-stamp < timedelta(minutes=20): stale=False
  except Exception: pass
 with scan_state_lock:
  if scan_state['running'] or not stale: return False
  scan_state['running']=True
  scan_state['started_at']=datetime.now().astimezone().isoformat(timespec='seconds')
  scan_state['message']='Iniciando consulta automática de todas as fontes...'
  scan_state['running']=False
 threading.Thread(target=run_scan,daemon=True,name='SIGA-auto-scan').start()
 return True

@app.after_request
def prevent_stale_browser_cache(response):
 # Evita que Chrome reutilize HTML antigo após atualização do SIGA.
 if request.path == '/' or request.path.startswith('/api/') or request.path.startswith('/oportunidade/'):
  response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
  response.headers['Pragma']='no-cache'
  response.headers['Expires']='0'
  response.headers.pop('ETag',None)
 return response

@app.route('/')
def home():
 start_background_scan()
 return render_template('index.html',sources=SOURCES,version=APP_VERSION,release=APP_RELEASE,current_page=request.args.get('pagina','inicio'))

@app.route('/api/scan-status')
def scan_status():
 c=db()
 latest=c.execute('SELECT MAX(checked_at) FROM checks').fetchone()[0]
 total=c.execute('SELECT COUNT(*) FROM opportunities').fetchone()[0]
 c.close()
 with scan_state_lock: state=dict(scan_state)
 return jsonify({'running':state['running'],'started_at':state['started_at'],'finished_at':state['finished_at'],'message':state['message'],'results':state['results'],'last_check':latest,'total':total,'sources_total':len(SOURCES),'version':APP_VERSION})
# Vocabulário de correção e expansão semântica: sugestões são clicáveis e viram busca literal.
SEARCH_TERMS={
 'agroindustria':['agroindústria','agroindústria familiar','agroindústria sustentável'],
 'agronegocio':['agronegócio','agricultura','agropecuária'],
 'agricultura':['agricultura familiar','agricultura de precisão','agropecuária'],
 'reciclagem':['reciclagem','economia circular','gestão de resíduos'],
 'inteligencia artificial':['inteligência artificial','IA','aprendizado de máquina'],
 'inovacao':['inovação','pesquisa e desenvolvimento','desenvolvimento tecnológico'],
 'industria':['indústria','indústria 4.0','manufatura avançada'],
 'energia':['energia renovável','eficiência energética','transição energética'],
 'saude':['saúde','biotecnologia','tecnologia em saúde'],
 'educacao':['educação','formação profissional','pesquisa educacional'],
 'sustentabilidade':['sustentabilidade','descarbonização','economia circular'],
 'meio ambiente':['meio ambiente','recuperação ambiental','resíduos sólidos'],
 'startup':['startup','empresa nascente','empreendedorismo inovador'],
 'microempresa':['microempresa','micro e pequena empresa','MPE'],
 'pdi':['pesquisa, desenvolvimento e inovação','PD&I','desenvolvimento tecnológico'],
}
SEMANTIC_GROUPS={
 'agroindustria':['agroindústria','agroindústria familiar','agroindústria sustentável','agtech','agropecuária','processamento de alimentos'],
 'agro':['agronegócio','agricultura de precisão','agtech','bioinsumos','segurança alimentar','agricultura familiar'],
 'industria':['indústria','manufatura avançada','indústria 4.0','automação industrial','processos produtivos'],
 'energia':['eficiência energética','energia renovável','transição energética','armazenamento de energia','descarbonização'],
 'reciclagem':['economia circular','gestão de resíduos','reaproveitamento de materiais','logística reversa'],
 'ia':['inteligência artificial','aprendizado de máquina','machine learning','ciência de dados'],
 'saude':['saúde','biotecnologia','tecnologia em saúde','dispositivos médicos'],
 'meio ambiente':['sustentabilidade','recuperação ambiental','saneamento','mudanças climáticas'],
 'inovacao':['inovação','pesquisa e desenvolvimento','desenvolvimento tecnológico','PD&I','TRL'],
 'construcao':['construção civil','materiais avançados','eficiência construtiva','habitação'],
 'petroleo':['petróleo e gás','energia','PD&I ANP','descarbonização'],
 'educacao':['educação','formação profissional','pesquisa educacional','CAPES','CNPq'],
 'startup':['startup','empresa de base tecnológica','empreendedorismo inovador','Centelha','PIPE','Tecnova'],
}
ALIASES={'agruindustria':'agroindústria','agro industria':'agroindústria','agroindustia':'agroindústria','agronegocio':'agronegócio','agronegóssio':'agronegócio','reciclagem':'reciclagem'}
@app.route('/api/suggest')
def suggest():
 from difflib import get_close_matches
 raw=request.args.get('q','').strip()
 if len(raw)<3: return jsonify({'suggestions':[],'corrected':None})
 n=norm(raw); compact=n.replace(' ','')
 keys=list(SEARCH_TERMS)+list(ALIASES)
 direct=ALIASES.get(n) or ALIASES.get(compact)
 if not direct:
  matches=get_close_matches(compact,keys,n=1,cutoff=0.68)
  if matches: direct=ALIASES.get(matches[0],matches[0])
 suggestions=[]
 if direct:
  suggestions.append(direct)
  suggestions.extend(SEARCH_TERMS.get(norm(direct).replace(' ',''),SEARCH_TERMS.get(norm(direct),[])))
 elif n in SEARCH_TERMS:
  suggestions=[raw]+SEARCH_TERMS[n]
 # Expansão semântica por tema; sugestão é opcional e clicável.
 for key, vals in SEMANTIC_GROUPS.items():
  if key in n or any(norm(v) in n for v in vals): suggestions.extend(vals)
 else:
  suggestions=[raw]
 # termos existentes no catálogo de oportunidades também podem completar a busca
 c=db()
 try:
  rows=c.execute('SELECT DISTINCT title FROM opportunities ORDER BY checked_at DESC LIMIT 500').fetchall()
  candidates=[r['title'] for r in rows]
  close=get_close_matches(raw,candidates,n=3,cutoff=0.55)
  suggestions.extend(close)
 finally: c.close()
 clean=[]; seen=set()
 for item in suggestions:
  k=norm(item)
  if k and k not in seen: seen.add(k); clean.append(item)
 return jsonify({'suggestions':clean[:7],'corrected':direct})

@app.route('/api/opportunities')
def opportunities():
 q=request.args.get('q','').strip(); source=request.args.get('source',''); stage=request.args.get('stage',''); saved=request.args.get('saved',''); view=request.args.get('view','all')
 c=db(); sql='SELECT * FROM opportunities WHERE 1=1'; args=[]
 # A busca textual normalizada é aplicada após a leitura para ignorar acentos e caixa.
 if source: sql+=' AND source=?'; args.append(source)
 if stage: sql+=' AND stage=?'; args.append(stage)
 if saved=='1': sql+=' AND saved=1'
 rows=[dict(x) for x in c.execute(sql+' ORDER BY checked_at DESC',args).fetchall()]
 if view=='news': rows=[x for x in rows if not x.get('manual')]
 # Novidades: primeiro data de publicação explícita; sem ela, primeira identificação pelo SIGA.
 if view=='news': rows.sort(key=lambda x:(x.get('published_at') or x.get('first_seen_at') or x.get('checked_at') or ''),reverse=True)
 if q:
  needle=norm(q)
  expanded=[needle]
  for key, vals in SEMANTIC_GROUPS.items():
   if key in needle or any(norm(v) in needle for v in vals): expanded.extend(norm(v) for v in vals)
  expanded=list(dict.fromkeys(x for x in expanded if x))
  def relevance(item):
   title=norm(item.get('title') or ''); body=norm((item.get('snippet') or '')+' '+(item.get('source') or ''))
   hay=title+' '+body
   if needle in hay: return 100 + (30 if needle in title else 0)
   for variant in expanded[1:]:
    if variant in hay: return 65 + (20 if variant in title else 0)
   terms=[t for t in needle.split() if len(t)>2]
   if not terms: return 0
   score=0
   for term in terms:
    if term in hay: score+=10 + (5 if term in title else 0); continue
    best=max((SequenceMatcher(None,term,w).ratio() for w in hay.split()),default=0)
    if best>=0.82: score+=4*best
   return score
  ranked=[(relevance(x),x) for x in rows]
  rows=[x for score,x in ranked if score>=4*max(1,len([t for t in needle.split() if len(t)>2]))*0.45]
  rows.sort(key=lambda x:relevance(x),reverse=True)
 checks=[dict(x) for x in c.execute('SELECT * FROM checks ORDER BY id DESC LIMIT 100').fetchall()]
 latest=c.execute('SELECT MAX(checked_at) FROM checks').fetchone()[0]
 last_ok=c.execute("SELECT MAX(checked_at) FROM checks WHERE status='OK'").fetchone()[0]
 new_count=c.execute('SELECT COUNT(*) FROM opportunities WHERE manual=0').fetchone()[0]
 c.close()
 for x in rows: x['tags']=infer_tags((x.get('title') or '')+' '+(x.get('snippet') or '')+' '+(x.get('source') or ''))
 # Filtros multi-seleção: OR dentro do grupo, AND entre grupos.
 for group in ['tipo','publico','regiao','tema','porte','estado','execucao','ict','contrapartida','cooperacao','maturidade','finalidade','participacao']:
  selected=request.args.getlist(group)
  if selected: rows=[x for x in rows if set(selected).intersection(x['tags'].get(group,[]))]
 # Faixa de valor: somente restringe quando o valor foi identificado no texto.
 min_value=request.args.get('valor_min','').strip()
 max_value=request.args.get('valor_max','').strip()
 def amount_of(item):
  txt=norm((item.get('title') or '')+' '+(item.get('snippet') or ''))
  vals=[]
  for m in re.finditer(r'r\$\s*([0-9.]+(?:,[0-9]{1,2})?)',txt):
   try: vals.append(float(m.group(1).replace('.','').replace(',','.')))
   except ValueError: pass
  return max(vals) if vals else None
 if min_value or max_value:
  try: lo=float(min_value.replace('.','').replace(',','.')) if min_value else 0
  except ValueError: lo=0
  try: hi=float(max_value.replace('.','').replace(',','.')) if max_value else float('inf')
  except ValueError: hi=float('inf')
  rows=[x for x in rows if amount_of(x) is not None and lo<=amount_of(x)<=hi]
 status=request.args.getlist('status')
 if status: rows=[x for x in rows if any((s=='Aberta' and x['status'].startswith('Aberta')) or (s=='Fluxo contínuo' and x['status']=='Fluxo contínuo') or (s=='Encerrada' and x['status']=='Encerrada') or (s=='Não confirmada' and x['status']=='Situação não confirmada') for s in status)]
 typ=request.args.getlist('modalidade')
 if typ: rows=[x for x in rows if any((v=='Não reembolsável' and 'Não reembolsável' in x['classification']) or (v=='Reembolsável' and 'Reembolsável' in x['classification']) or (v=='A confirmar' and 'confirmar' in x['classification']) for v in typ)]
 c2=db(); stats={'total':c2.execute('SELECT COUNT(*) FROM opportunities').fetchone()[0],'saved':c2.execute('SELECT COUNT(*) FROM opportunities WHERE saved=1').fetchone()[0],'sources_ok':c2.execute("SELECT COUNT(DISTINCT source) FROM checks WHERE id IN (SELECT MAX(id) FROM checks GROUP BY source) AND status='OK'").fetchone()[0]}; c2.close()
 if view!='news': rows.sort(key=lambda x:(0 if 'Não reembolsável' in (x.get('classification') or '') else 1,
                         0 if (x.get('status') or '').startswith('Aberta') else 1,
                         x.get('deadline') or '9999-99-99'))
 return jsonify({'items':rows,'checks':checks,'stats':stats,'last_update':latest,'last_success':last_ok,'new_count':new_count})
@app.route('/api/scan',methods=['POST'])
def scan(): return jsonify({'results':run_scan()})
@app.route('/api/manual',methods=['POST'])
def manual():
 d=request.get_json(force=True); title=d.get('title','').strip(); url=d.get('url','').strip()
 if not title or not url: return jsonify({'error':'Informe título e link oficial.'}),400
 if not url.startswith(('http://','https://')): return jsonify({'error':'Informe um link HTTP ou HTTPS válido.'}),400
 cl,sc=classify(title+' '+d.get('snippet','')); status=d.get('status','Situação não confirmada'); now=datetime.now().astimezone().isoformat(timespec='seconds')
 c=db()
 try: c.execute('INSERT INTO opportunities(source,title,url,snippet,classification,status,score,checked_at,manual,deadline,status_reason,updated_at,published_at,first_seen_at) VALUES(?,?,?,?,?,?,?,?,1,?,?,?,?,?)',(d.get('source','Cadastro manual'),title,url,d.get('snippet',''),cl,status,sc,now,d.get('deadline') or None,'Cadastro manual; validar no edital oficial.',now,None,now)); c.commit()
 except sqlite3.IntegrityError: c.close(); return jsonify({'error':'Este link já está cadastrado.'}),409
 c.close(); return jsonify({'ok':True})
@app.route('/api/opportunity/<int:oid>',methods=['PATCH'])
def update_opportunity(oid):
 d=request.get_json(force=True); allowed={'saved','stage','notes'}; updates={k:d[k] for k in allowed if k in d}
 if not updates: return jsonify({'error':'Nenhuma alteração informada.'}),400
 if 'stage' in updates and updates['stage'] not in ['Não analisada','Em análise','Projeto em elaboração','Documentação','Submetida','Aprovada','Reprovada','Descartada']: return jsonify({'error':'Etapa inválida.'}),400
 if 'saved' in updates: updates['saved']=1 if updates['saved'] else 0
 updates['updated_at']=datetime.now().astimezone().isoformat(timespec='seconds')
 c=db(); c.execute('UPDATE opportunities SET '+','.join(k+'=?' for k in updates)+' WHERE id=?',list(updates.values())+[oid]); c.commit(); ok=c.total_changes>0; c.close()
 return jsonify({'ok':bool(ok)})
@app.route('/api/sources')
def sources():
 c=db(); checks=[dict(x) for x in c.execute('SELECT c.* FROM checks c JOIN (SELECT source,MAX(id) mid FROM checks GROUP BY source) x ON c.id=x.mid').fetchall()]; c.close()
 return jsonify({'sources':SOURCES,'checks':checks,'version':APP_VERSION})
@app.route('/export.csv')
def export():
 c=db(); rows=c.execute('SELECT source,title,url,classification,status,deadline,stage,saved,score,snippet,checked_at FROM opportunities ORDER BY checked_at DESC').fetchall(); c.close()
 out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(['Fonte','Oportunidade','Link oficial','Modalidade (indício)','Situação','Prazo','Etapa','Favorita','Pontuação indicativa','Resumo','Última consulta']); w.writerows([tuple(r) for r in rows])
 mem=io.BytesIO(('\ufeff'+out.getvalue()).encode('utf-8')); mem.seek(0); return send_file(mem,mimetype='text/csv',as_attachment=True,download_name='SIGA_FOMENTO_base_completa.csv')
@app.route('/oportunidade/<int:oid>')
def opportunity_preview(oid):
 c=db(); item=c.execute('SELECT * FROM opportunities WHERE id=?',(oid,)).fetchone(); c.close()
 if not item: return 'Oportunidade não encontrada.',404
 return render_template('opportunity.html',item=dict(item),version=APP_VERSION)

def get_edital_document(oid,force=False):
 from edital_qa import fetch_document
 c=db(); row=c.execute('SELECT * FROM edital_documents WHERE opportunity_id=?',(oid,)).fetchone()
 if row and row['content'] and not force: c.close(); return dict(row)
 item=c.execute('SELECT * FROM opportunities WHERE id=?',(oid,)).fetchone(); c.close()
 if not item: raise ValueError('Oportunidade não encontrada.')
 try:
  doc_url,content,pages=fetch_document(item['url']); now=datetime.now().astimezone().isoformat(timespec='seconds')
  c=db(); c.execute("INSERT INTO edital_documents(opportunity_id,document_url,content,page_map,fetched_at,fetch_status,fetch_message) VALUES(?,?,?,?,?,'OK','Documento extraído') ON CONFLICT(opportunity_id) DO UPDATE SET document_url=excluded.document_url,content=excluded.content,page_map=excluded.page_map,fetched_at=excluded.fetched_at,fetch_status='OK',fetch_message=excluded.fetch_message",(oid,doc_url,content,json.dumps(pages,ensure_ascii=False),now)); c.commit(); row=c.execute('SELECT * FROM edital_documents WHERE opportunity_id=?',(oid,)).fetchone(); c.close(); return dict(row)
 except Exception as e:
  now=datetime.now().astimezone().isoformat(timespec='seconds'); c=db(); c.execute("INSERT INTO edital_documents(opportunity_id,fetched_at,fetch_status,fetch_message) VALUES(?,?,'ERRO',?) ON CONFLICT(opportunity_id) DO UPDATE SET fetched_at=excluded.fetched_at,fetch_status='ERRO',fetch_message=excluded.fetch_message",(oid,now,str(e)[:500])); c.commit(); c.close(); raise

@app.route('/api/opportunity/<int:oid>/brief',methods=['POST'])
def opportunity_brief(oid):
 try:
  doc=get_edital_document(oid,force=bool((request.get_json(silent=True) or {}).get('refresh'))); pages=json.loads(doc.get('page_map') or '[]')
  return jsonify({'ok':True,'document_url':doc.get('document_url'),'fetched_at':doc.get('fetched_at'),'pages':len(pages),'characters':len(doc.get('content') or ''),'message':'Documento pronto para perguntas.'})
 except Exception as e: return jsonify({'ok':False,'error':str(e)}),422

@app.route('/api/opportunity/<int:oid>/ask',methods=['POST'])
def opportunity_ask(oid):
 from edital_qa import answer_document, generate_ai_answer
 d=request.get_json(force=True); question=(d.get('question') or '').strip()
 if len(question)<4: return jsonify({'error':'Escreva uma pergunta um pouco mais completa.'}),400
 try:
  doc=get_edital_document(oid); result=answer_document(doc['content'],json.loads(doc.get('page_map') or '[]'),question)
  c=db(); item=c.execute('SELECT title,source FROM opportunities WHERE id=?',(oid,)).fetchone(); c.close()
  ai_answer=generate_ai_answer(question,item['title'],item['source'],doc.get('document_url'),result.get('evidence',[]))
  if ai_answer: result['answer']=ai_answer; result['mode']='IA conectada'
  else: result['mode']='Leitura local por evidências'
  result.update({'document_url':doc.get('document_url'),'fetched_at':doc.get('fetched_at')}); return jsonify(result)
 except Exception as e: return jsonify({'error':str(e)}),422

@app.route('/health')
def health(): return jsonify({'status':'ok','version':APP_VERSION,'database':os.path.exists(DB)})
if __name__=='__main__':
 db(); start_background_scan(force=True); print(f'\nSIGA FOMENTO v{APP_VERSION}: http://127.0.0.1:5055\nTodas as oportunidades cadastradas são exibidas por padrão.\n'); app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5055)),debug=False)
