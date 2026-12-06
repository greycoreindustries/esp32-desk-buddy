# Feed the exact header lines the firmware writes + the C-framed chunked body into
# h11 (strict HTTP/1.1 server-side parser, as used by uvicorn) and python-multipart
# (as used by FastAPI), then decode the extracted WAV with ffmpeg from a pipe.
import h11, subprocess, hashlib
from python_multipart.multipart import MultipartParser, parse_options_header
B='----deskbuddy7f3a'
hdr=(f'POST /openai/v1/audio/transcriptions HTTP/1.1\r\nHost: api.groq.com\r\nAuthorization: Bearer testkey123\r\n'
     f'Content-Type: multipart/form-data; boundary=B\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n').encode()
body=open('c_body.bin','rb').read()
conn=h11.Connection(h11.SERVER); conn.receive_data(hdr+body)
data=b''; ended=False
while True:
    ev=conn.next_event()
    if isinstance(ev,h11.Request): print('request:',ev.method,ev.target.decode(),[(k.decode(),v.decode()) for k,v in ev.headers])
    elif isinstance(ev,h11.Data): data+=bytes(ev.data)
    elif isinstance(ev,h11.EndOfMessage): ended=True; break
    elif ev is h11.NEED_DATA: break
print('h11 reached EndOfMessage:',ended,' body bytes:',len(data))
fields={}; cur={}; filedata=b''
def on_part_begin(): cur.clear(); cur['h']={}; cur['d']=b''
def on_header_field(d,s,e): cur['f']=d[s:e].lower()
def on_header_value(d,s,e): cur['h'][cur['f']]=d[s:e]
def on_part_data(d,s,e): cur['d']+=d[s:e]
def on_part_end():
    global filedata
    cd=cur['h'][b'content-disposition']
    if b'filename' in cd: filedata=cur['d']
    else: fields[cd.split(b'name="')[1].split(b'"')[0].decode()]=cur['d'].decode()
p=MultipartParser(b'B',{'on_part_begin':on_part_begin,'on_header_field':on_header_field,'on_header_value':on_header_value,'on_part_data':on_part_data,'on_part_end':on_part_end})
p.write(data); p.finalize()
print('form fields:',fields,' file part bytes:',len(filedata))
pcm=open('c_pcm.raw','rb').read()
print('file = 44-byte WAV hdr + PCM identical to what was sent:', filedata[44:]==pcm, '| header:',filedata[:4],filedata[36:40], hex(int.from_bytes(filedata[4:8],'little')), hex(int.from_bytes(filedata[40:44],'little')), 'sr',int.from_bytes(filedata[24:28],'little'))
r=subprocess.run(['ffmpeg','-v','error','-f','wav','-i','pipe:0','-f','s16le','-ac','1','-ar','8000','pipe:1'],input=filedata,capture_output=True)
print('ffmpeg decode rc',r.returncode,'decoded bytes',len(r.stdout),'== sent pcm bytes',len(pcm),'| stderr:',r.stderr.decode().strip()[:150])
