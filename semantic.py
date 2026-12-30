"""Local MiniLM retrieval over catalog concepts, with edition-specific chapter lookup."""
from pathlib import Path
import re
import threading
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from chapters import CHAPTERS

root=Path(__file__).parent/'model'
tokenizer=Tokenizer.from_file(str(root/'tokenizer.json'))
tokenizer.enable_padding()
tokenizer.enable_truncation(max_length=96)
options=ort.SessionOptions()
options.intra_op_num_threads=2
model=ort.InferenceSession(str(root/'encoder.onnx'),options,providers=['CPUExecutionProvider'])
stored={}
index_path=root.parent/'catalog-index.npz'
if index_path.exists():
    with np.load(index_path) as data:
        vectors=data['vectors'].astype('float32')
        vectors/=np.maximum(1e-8,np.linalg.norm(vectors,axis=1,keepdims=True))
        stored=dict(zip((n.decode() for n in data['names']),vectors))
cache={}
lock=threading.Lock()
aliases={'ml':'machine learning','ai':'artificial intelligence','cnn':'convolutional networks',
         'rnn':'recurrent neural networks','ann':'neural networks','nlp':'natural language processing',
         'dsa':'data structures and algorithms','cv':'computer vision'}

def encode(strings):
    batch=tokenizer.encode_batch(strings)
    ids=np.array([t.ids for t in batch],dtype=np.int64)
    mask=np.array([t.attention_mask for t in batch],dtype=np.int64)
    hidden=model.run(None,dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids)))[0]
    pooled=(hidden*mask[...,None].astype('float32')).sum(axis=1)
    return pooled/np.maximum(1e-8,np.linalg.norm(pooled,axis=1,keepdims=True))

def index_vectors(labels):
    with lock:
        if len(cache)>50000:
            cache.clear()
        missing=[t for t in labels if t not in cache and t not in stored]
        for i in range(0,len(missing),64):
            batch=missing[i:i+64]
            cache.update(zip(batch,encode(batch)))
        return np.stack([stored[t] if t in stored else cache[t] for t in labels])

def parse_units(text):
    parts=re.split(r'(?im)^[ \t]*(?:unit|module|chapter)[ \t.:–—-]*([ivxl]+|\d+)\b',text)
    groups=zip(parts[1::2],parts[2::2]) if len(parts)>1 else [('',text)]
    units=[]
    for n,body in groups:
        phrases=[]
        for t in re.split(r'[\n,;|•:]+|\s+&\s+|\s+and\s+',body,flags=re.I):
            t=re.sub(r'^\s*\d+[.)]\s*','',t).strip(' .–—-\t\r')
            if re.search('[a-zA-Z]',t) and not re.fullmatch(r'\d+\s*(?:hours?|hrs?)',t,re.I):
                phrases.append(t)
        units.append(('Unit '+n.upper() if n else 'All topics',list(dict.fromkeys(phrases))))
    if len(units)>60 or sum(len(t) for _,t in units)>300:
        raise ValueError('Please analyze up to 60 units and 300 topics at a time.')
    return units

def normalize(t):
    return re.sub(r'\b(?:ml|ai|cnns?|rnns?|anns?|nlp|cv|dsa)\b',
                  lambda m:aliases[m[0].rstrip('s')],t.lower())

def recommend(text,catalog):
    units=parse_units(text)
    vocabulary={}
    entries=[]
    for book in catalog:
        chapters=CHAPTERS.get(book['isbn'],{t:t for t in book.get('contents',[])})
        labels=list(dict.fromkeys(t.strip() for t in
            [*book['topics'].split(', '),*chapters,book['subject'],book['title']] if t.strip()))
        indices=[vocabulary.setdefault(t.lower(),len(vocabulary)) for t in labels]
        entries.append((book,chapters,labels,indices))
    vectors=index_vectors(list(vocabulary)) if vocabulary else None
    output=[]
    for name,phrases in units:
        ranked=[]
        queries=[normalize(t) for t in phrases]
        if queries and entries:
            scores=encode(queries)@vectors.T
            for i,q in enumerate(queries):
                if q in vocabulary:
                    scores[i,vocabulary[q]]=1
            peaks=scores.max(axis=0)
            for book,chapters,labels,idx in entries:
                if not any(peaks[k]>=.52 for k in idx):
                    continue
                sims=scores[:,idx].copy()
                for j,label in enumerate(labels):
                    term=label.lower()
                    for i,q in enumerate(queries):
                        if term==q:
                            sims[i,j]=1
                        elif len(term)>3 and term not in ('programming','search','algorithms','structures') and ' '+term+' ' in ' '+q+' ':
                            sims[i,j]=max(.87,sims[i,j])
                for j,label in enumerate(labels):
                    if label.lower() in ('programming','structures','algorithms','search'):
                        sims[:,j]=np.where(sims[:,j]>.8,sims[:,j],0)
                best=sims.max(axis=1)
                if best.max()<.52:
                    continue
                strengths=np.where(sims>=best[:,None]-.035,sims,0).max(axis=0)
                hits=[labels[j] for j in np.argsort(-strengths,kind='stable')
                      if strengths[j]>=.48 and labels[j]!=book['title']][:6]
                if not hits:
                    hits=[labels[strengths.argmax()]]
                refs=list(dict.fromkeys(chapters[h] for h in hits if h in chapters))
                if book.get('contents'):
                    # Select table-of-contents entries independently from subject labels.
                    refs=[labels[j] for j in np.argsort(-sims.max(axis=0))
                          if labels[j] in chapters and sims[:,j].max()>=.49][:3]
                    hits=[phrases[i] for i in range(len(phrases)) if best[i]>=.48][:6]
                coverage=np.where(best>=.48,best,0).mean()
                score=round(float(100*(.65*coverage+.25*best.max()+.10*bool(refs))))
                ranked.append(dict(book,hits=hits,chapters=refs,score=min(score,100)))
        ranked.sort(key=lambda b:(-b['score'],-len(b['hits'])))
        output.append(dict(unit=name,topics=phrases,books=ranked[:10]))
    return output
