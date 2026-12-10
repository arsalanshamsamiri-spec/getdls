import sys, json
from faster_whisper import WhisperModel
m = WhisperModel(sys.argv[2] if len(sys.argv)>2 else 'base.en', device='cpu', compute_type='int8', cpu_threads=2)
import wave, numpy as np
wf=wave.open(sys.argv[1]); a=np.frombuffer(wf.readframes(wf.getnframes()),dtype=np.int16).astype(np.float32)/32768
segs, _ = m.transcribe(a, word_timestamps=True, vad_filter=True, beam_size=1)
out=[]
for s in segs:
    out.append({'s':round(s.start,2),'e':round(s.end,2),'t':s.text.strip(),'w':[[round(w.start,2),round(w.end,2),w.word.strip()] for w in s.words]})
json.dump(out, open(sys.argv[1].rsplit('.',1)[0]+'.json','w'))
for s in out: print(f"{int(s['s']//60):02d}:{s['s']%60:05.2f} {s['t']}")
