import hashlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


r=Path(__file__).resolve().parent


def run(s,b=True):
    with TemporaryDirectory()as t:
        p=Path(t)/"test.s"
        p.write_text(s,encoding="utf-8")
        x=subprocess.run([sys.executable,str(r/"assembler.py"),str(p)],
                           capture_output=True,text=True)
        if not b:
            assert x.returncode==1,x.stderr
            assert x.stderr.startswith("error:"),x.stderr
            assert not p.with_suffix(".bin").exists()
            assert not p.with_suffix(".lst").exists()
            return
        assert x.returncode==0,x.stderr
        return p.with_suffix(".bin").read_bytes(),p.with_suffix(".lst").read_text(encoding="utf-8")


def word(s):
    d,l=run(s)
    return int.from_bytes(d[:4],"little")


assert word("addi a0,zero,1")==0x00100513
assert word("sw t0,8(sp)")==0x00512423
assert word("beq a0,a1,+8")==0x00B50463
assert word("jal ra,+8")==0x008000EF
assert word("ret")==0x00008067
assert word("mret")==0x30200073

s='''li a0,N
la a1,msg
j end
.equ N,SMALL
.equ SMALL,7
end: ret
.data
msg: .asciz "ok"
.align 2
.word msg,_bss_end
.bss
.align 4
buf: .space 20
'''
d,l=run(s)
y={}
for s in l.split("\nSYMBOLS\n")[1].splitlines():
    a=s.split()
    y[a[0]]=int(a[1],16)
assert len(d)==44
assert y["end"]==0x10010
assert y["msg"]==0x10020
assert y["buf"]==0x10030
assert y["_bss_end"]==0x10044
assert d[32:]==b"ok\0\0\x20\x00\x01\x00\x44\x00\x01\x00"

d,l=run('.data\n.ascii "#,\\\""\n.asciz "\\b\\r\\n\\t\\0\\\\"')
assert d==b'#,\"\b\r\n\t\0\\\0'

b=[
    "j nowhere","loop: nop\nloop: ret","addi a0,a0,2048",
    "lw a0,-2049(sp)","slli a0,a0,32","add a0,a1","lw x32,0(sp)",
    "beq a0,a1,3","beq a0,a1,4096","jal ra,1048576","csrsi mie,32",
    ".word 4294967296",".bss\n.word 0",".word missing",
    ".equ A,B\n.equ B,A","la a0,0x100000000",
    ".text\n.byte 1\nret",".data\n.byte 0\n.word 1"
]
for s in b:
    run(s,False)

a=[
    (716,"5c9f9c669211ed4f4d044d3d36e1e85981c4f537fe287070afb8ab15af8c7f93"),
    (796,"bf4dc2a0d47b7603cef7470c256bb575e19462b7aa5983a1ec5b282fc7322f0d"),
    (884,"94f14182674b7642e173f44c4f7414a0214d8200211168b0514757ae1e79db7d"),
    (2380,"4ae0d8482467f67391d0f2e6ea3c61480a2b6d4eb0571c9b88f69ced6be00584")
]
for i,(n,h)in enumerate(a,1):
    p=r/"examples"/f"asm_example{i}.s"
    d,l=run(p.read_text(encoding="utf-8-sig"))
    assert len(d)==n
    assert hashlib.sha256(d).hexdigest()==h
    assert l==p.with_suffix(".lst").read_text(encoding="utf-8")
    print(f"예제 {i} 통과 ({n} bytes)")
print("명령어, 주소 배치, 문자열, 오류 검사 통과")
