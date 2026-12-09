import sys, re, urllib.request, datetime as dt, xml.etree.ElementTree as ET
UA={'User-Agent':'Mozilla/5.0','Accept-Language':'en-US,en'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20).read().decode('utf-8','ignore')
def cid(h):
    if h.startswith('UC'): return h
    m=re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"',get('https://www.youtube.com/'+h))
    return m.group(1) if m else None
args=sys.argv[1:]; hours=24
if '--hours' in args: i=args.index('--hours'); hours=float(args[i+1]); del args[i:i+2]
now=dt.datetime.now(dt.timezone.utc); ns={'a':'http://www.w3.org/2005/Atom','m':'http://search.yahoo.com/mrss/','yt':'http://www.youtube.com/xml/schemas/2015'}
for h in args:
    try:
        c=cid(h); root=ET.fromstring(get('https://www.youtube.com/feeds/videos.xml?channel_id='+c))
    except Exception as e: print('##',h,'ERR',e); continue
    print('##',h,c)
    for e in root.findall('a:entry',ns):
        pub=dt.datetime.fromisoformat(e.find('a:published',ns).text)
        age=(now-pub).total_seconds()/3600
        if age>hours: continue
        vid=e.find('yt:videoId',ns).text; t=e.find('a:title',ns).text
        st=e.find('m:group/m:community/m:statistics',ns); v=st.get('views') if st is not None else '?'
        link=e.find('a:link',ns).get('href')
        print(f'  {age:5.1f}h  {v:>9} views  {vid}  {"SHORT " if "/shorts/" in link else ""}{t}')
