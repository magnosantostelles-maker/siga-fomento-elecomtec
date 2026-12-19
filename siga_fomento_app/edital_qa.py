import re, json
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from datetime import datetime

HEADERS={'User-Agent':'Mozilla/5.0 (compatible; SIGAFomento/5.0)'}

def fetch_document(url):
    if not url.startswith(('http://','https://')): raise ValueError('Link oficial inválido.')
    headers={**HEADERS,'Accept':'text/html,application/pdf,*/*;q=0.8'}
    r=requests.get(url,headers=headers,timeout=35,allow_redirects=True,stream=True); r.raise_for_status()
    data=r.raw.read(25*1024*1024+1,decode_content=True)
    if len(data)>25*1024*1024: raise ValueError('O documento ultrapassa o limite de 25 MB.')
    doc_url=r.url; pages=[]
    def pdf_pages(blob):
        import pymupdf
        doc=pymupdf.open(stream=blob,filetype='pdf'); out=[]
        for i,p in enumerate(doc):
            t=p.get_text('text')
            if t.strip(): out.append({'page':i+1,'text':t})
        doc.close(); return out
    if 'pdf' in (r.headers.get('Content-Type') or '').lower() or data[:4]==b'%PDF':
        pages=pdf_pages(data)
    else:
        soup=BeautifulSoup(data,'html.parser')
        for x in soup(['script','style','noscript','nav','footer','header']): x.decompose()
        html='\n'.join(soup.stripped_strings); host=urlparse(r.url).netloc
        pdfs=[]
        for a in soup.find_all('a',href=True):
            h=urljoin(r.url,a['href']); label=' '.join(a.get_text(' ',strip=True).split())
            if '.pdf' in h.lower() or any(w in label.lower() for w in ['baixar edital','edital completo','regulamento','chamada pública','chamada publica','anexo']):
                if h.startswith('https://') or urlparse(h).netloc in ('',host): pdfs.append((label,h))
        selected=next((h for label,h in pdfs if any(w in (label+' '+h).lower() for w in ['edital','regulamento','chamada','anexo'])),None)
        if selected:
            pr=requests.get(selected,headers=headers,timeout=35); pr.raise_for_status()
            if len(pr.content)>25*1024*1024: raise ValueError('O edital PDF ultrapassa 25 MB.')
            if pr.content[:4]==b'%PDF': pages=pdf_pages(pr.content); doc_url=pr.url
        if not pages and html: pages=[{'page':None,'text':html}]
    content='\n\n'.join(p['text'] for p in pages)
    if len(content.strip())<120: raise ValueError('Não foi possível extrair texto suficiente. O arquivo pode ser digitalizado, protegido ou exigir OCR.')
    return doc_url,content,pages

def answer_document(content,pages,question):
    from difflib import SequenceMatcher
    def norm(s):
        import unicodedata
        return re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()).strip()
    q=norm(question); terms=[x for x in q.split() if len(x)>2]
    aliases={
      'simples nacional':['simples nacional','regime tributario','microempresa','empresa de pequeno porte','epp','mei','tributacao'],
      'mei':['mei','microempreendedor individual','microempresa','simples nacional'],
      'cnpj':['cnpj','pessoa juridica','empresa proponente','proponente'],
      'contrapartida':['contrapartida','aporte financeiro','contrapartida economica','contrapartida financeira'],
      'prazo':['prazo','cronograma','data limite','encerramento','submissao','inscricao'],
      'quem pode participar':['elegibilidade','beneficiarios','proponente','publico alvo','quem pode','requisitos'],
      'empresa':['empresa','pessoa juridica','cnpj','sociedade empresaria','microempresa','epp'],
      'documentos':['documentos exigidos','documentacao','documentos obrigatorios','certidao','comprovante','anexos','habilitacao']}
    expanded=list(terms)
    for k,vals in aliases.items():
        if k in q or any(norm(v) in q for v in vals): expanded.extend(norm(v) for v in vals)
    expanded=list(dict.fromkeys(x for x in expanded if x))
    chunks=[]
    for pg in (pages or [{'page':None,'text':content}]):
        for para in [x.strip() for x in re.split(r'\n+',pg.get('text','')) if len(x.strip())>25]:
            n=norm(para); score=sum(3 for t in expanded if t in n)
            if any(x in q for x in ['prazo','quando termina','data limite','inscricao']) and re.search(r'\b(20\d{2}|\d{1,2}/\d{1,2})\b',para): score+=6
            if any(x in q for x in ['documento','documentos','certidao','habilitacao']) and any(x in n for x in ['documento','certidao','comprovante','habilitacao','anexo']): score+=5
            if score: chunks.append((score,pg.get('page'),para))
    chunks.sort(key=lambda x:x[0],reverse=True); selected=[]; seen=set()
    for score,page,txt in chunks:
        k=norm(txt)[:180]
        if k in seen: continue
        seen.add(k); selected.append({'score':score,'page':page,'text':txt[:1300]})
        if len(selected)==7: break
    if not selected:
        return {'answer':'Não encontrei no texto extraído do edital um trecho suficiente para responder com segurança. Isso não significa que a condição seja permitida ou proibida. Confira os itens de elegibilidade, público-alvo e condições de participação.','confidence':'Baixa','evidence':[],'caveat':'A informação não foi localizada no documento disponível.'}
    joined=norm(' '.join(x['text'] for x in selected))
    if any(x in q for x in ['simples nacional','mei','microempresa','empresa de pequeno porte','epp']):
        pos=any(x in joined for x in ['simples nacional','microempresa','empresa de pequeno porte','epp','mei','micro e pequena empresa'])
        neg=any(x in joined for x in ['vedada a participacao de empresa','nao poderao participar empresas','nao se admite empresa'])
        if pos and not neg:
            answer='O edital menciona empresas ou categorias empresariais compatíveis com esse enquadramento. Mas isso não comprova, sozinho, que toda empresa optante pelo Simples Nacional esteja habilitada. É preciso conferir todos os requisitos e restrições do proponente.'; confidence='Média'
        elif neg:
            answer='Há um trecho indicando restrição à participação de empresa ou de determinada categoria. A restrição pode depender do tipo de proponente; confira a cláusula integral antes de concluir.'; confidence='Média'
        else:
            answer='O texto localizado não confirma expressamente se uma empresa optante pelo Simples Nacional pode participar. Não é seguro responder sim ou não sem a cláusula específica de elegibilidade ou confirmação da instituição.'; confidence='Baixa'
    elif 'contrapartida' in q or 'aporte' in q:
        answer='Encontrei trechos relacionados à contrapartida ou ao aporte. Confira a página indicada para identificar percentual, forma de comprovação e momento do desembolso.'; confidence='Média'
    elif 'prazo' in q or 'inscricao' in q or 'quando termina' in q:
        answer='Encontrei trechos relacionados a prazo, inscrição ou cronograma. Confira a data e confirme também se houve retificação ou prorrogação posterior.'; confidence='Média'
    elif 'documento' in q or 'certidao' in q or 'habilitacao' in q:
        answer='Encontrei trechos sobre documentação e habilitação. A lista abaixo pode não incluir todos os anexos ou formulários; confira a seção de documentos obrigatórios do edital.'; confidence='Média'
    else:
        answer='Localizei os trechos mais relacionados à sua pergunta. A leitura abaixo é orientativa; confirme as condições completas no edital e em eventuais retificações.'; confidence='Média'
    return {'answer':answer,'confidence':confidence,'evidence':selected,'caveat':'Análise baseada no documento extraído. Não substitui o edital integral, anexos, retificações nem confirmação formal da instituição.'}

def generate_ai_answer(question, title, source, document_url, evidence):
    """Gera resposta conversacional opcional via OpenAI Responses API, sempre limitada às evidências."""
    import os
    key=os.getenv('OPENAI_API_KEY','').strip()
    if not key: return None
    model=os.getenv('SIGA_AI_MODEL','gpt-6-luna').strip() or 'gpt-6-luna'
    context='\n\n'.join((f"Página {e.get('page') or 'não identificada'}: {e['text']}") for e in evidence)
    payload={
      'model':model,
      'instructions':('Você é o assistente de leitura do SIGA FOMENTO. Responda em português brasileiro simples, direto e acessível para pessoa sem conhecimento técnico. '
       'Use primeiro as evidências do edital fornecidas. Não invente requisitos, datas, valores ou permissões. Se a informação não estiver comprovada, diga claramente que não foi possível confirmar. '
       'Diferencie o que o edital diz do que é inferência. Sempre cite as páginas dos trechos utilizados. Se não houver evidência suficiente, recomende consultar a instituição. Não dê parecer jurídico definitivo.'),
      'input':f"OPORTUNIDADE: {title}\nINSTITUIÇÃO: {source}\nLINK DO DOCUMENTO: {document_url}\n\nPERGUNTA DO USUÁRIO: {question}\n\nTRECHOS EXTRAÍDOS DO DOCUMENTO:\n{context}\n\nResponda de forma simples e indique as páginas."
    }
    r=requests.post('https://api.openai.com/v1/responses',headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json=payload,timeout=75)
    r.raise_for_status(); data=r.json(); parts=[]
    for item in data.get('output',[]):
        if item.get('type')=='message':
            for content in item.get('content',[]):
                if content.get('type')=='output_text': parts.append(content.get('text',''))
    answer='\n'.join(parts).strip()
    if not answer: return None
    return answer
