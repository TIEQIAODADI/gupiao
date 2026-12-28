from fetch import *
import pandas as pd,numpy as np
def bars(c,m):
 rows=sum([json.load(open(f'data/{c}-{a[:4]}-{m}.json')) for a,b in periods],[])
 return pd.DataFrame(rows,columns=['d','o','c','h','l','v']).set_index('d').astype(float)
if __name__=='__main__':
 for c in codes:
  try:b=bars(c,'raw');q=bars(c,'qfq')
  except:continue
  print(c,len(b),len(q),b.index.difference(q.index).tolist()[:3],b.c.pct_change().min().round(3),q.c.pct_change().min().round(3),(b.c-q.c).diff().round(3).value_counts().head(4).to_dict(), 'gaps',bars(codes[0],'raw').index.difference(b.index).tolist()[:3])
