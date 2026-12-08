import sys, re, json, urllib.request, urllib.parse
q=' '.join(sys.argv[1:]); sp='EgIIAg%3D%3D'  # upload date: today
u='https://www.youtube.com/results?search_query='+urllib.parse.quote(q)+'&sp='+sp
h=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept-Language':'en-US'}),timeout=20).read().decode('utf-8','ignore')
d=json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>',h).group(1))
def walk(o):
    if isinstance(o,dict):
        if 'videoRenderer' in o:
            v=o['videoRenderer']; yield v
        for x in o.values(): yield from walk(x)
    elif isinstance(o,list):
        for x in o: yield from walk(x)
for v in walk(d):
    t=v['title']['runs'][0]['text']; ch=v.get('ownerText',{}).get('runs',[{}])[0].get('text','')
    print(v['videoId'], v.get('lengthText',{}).get('simpleText','?'), v.get('publishedTimeText',{}).get('simpleText','?'), v.get('viewCountText',{}).get('simpleText','?'), '|', ch, '|', t)
