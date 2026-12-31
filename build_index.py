from collection_data import records
import numpy as np
from semantic import encode
labels=set()
for isbn,title,author,pub,year,topics,refs,lccn,lc in records:
    labels.update(x.strip().lower() for x in [title,*topics,*refs])
names=sorted(labels,key=lambda x:(len(x),x))
encoded=[]
for i in range(0,len(names),64):
    if i%3200==0:print(i,len(names),flush=True)
    encoded.append(np.rint(encode(names[i:i+64])*127).astype('int8'))
np.savez('catalog-index.npz',names=np.array([s.encode() for s in names]),vectors=np.vstack(encoded))
