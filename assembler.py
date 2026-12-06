import ast
import re
import sys
from pathlib import Path


T=0x10000
R={"x"+str(i):i for i in range(32)}
N="zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6".split()
R.update({s:i for i,s in enumerate(N)})
R["fp"]=8

C={
    "mstatus":0x300,"mie":0x304,"mtvec":0x305,
    "mscratch":0x340,"mepc":0x341,"mcause":0x342,
    "mtval":0x343,"mip":0x344,"mhartid":0xF14
}

A={
    "add":(0,0),"sub":(0,32),"sll":(1,0),
    "slt":(2,0),"sltu":(3,0),"xor":(4,0),
    "srl":(5,0),"sra":(5,32),"or":(6,0),"and":(7,0),
    "mul":(0,1),"mulh":(1,1),"mulhsu":(2,1),"mulhu":(3,1),
    "div":(4,1),"divu":(5,1),"rem":(6,1),"remu":(7,1)
}
I={"addi":0,"slti":2,"sltiu":3,"xori":4,"ori":6,"andi":7}
L={"lb":0,"lh":1,"lw":2,"lbu":4,"lhu":5}
S={"sb":0,"sh":1,"sw":2}
B={"beq":0,"bne":1,"blt":4,"bge":5,"bltu":6,"bgeu":7}
J={"csrrw":1,"csrrs":2,"csrrc":3,"csrrwi":5,"csrrsi":6,"csrrci":7}
F={"ecall":0x73,"ebreak":0x100073,"fence":0x0FF0000F,
         "mret":0x30200073,"wfi":0x10500073}

Q={}
for o in list(A)+list(I)+list(B)+list(J)+["slli","srli","srai"]:
    Q[o]=(3,)
for o in list(L)+list(S)+["lui","auipc","li","la","mv","not","neg","csrr","csrw","csrs","csrsi","csrci","beqz","bnez","bgtz","bltz"]:
    Q[o]=(2,)
for o in["bgt","ble","bgtu","bleu"]:
    Q[o]=(3,)
for o in["j","jr","call"]:
    Q[o]=(1,)
for o in list(F)+["nop","ret"]:
    Q[o]=(0,)
Q["jal"]=(1,2)
Q["jalr"]=(2,3)

P=r"[A-Za-z_.][A-Za-z0-9_.]*"
K=re.compile(r"'(?:\\.|[^'\\])*'|0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+|"+P)


def check(n,l,h):
    if not l<=n<=h:
        raise ValueError(f"range: {n}")
    return n


def reg(s):
    if s not in R:
        raise ValueError("register: "+s)
    return R[s]


def split(s,p):
    r=[]
    q=""
    e=False
    d=0
    j=0
    for i,c in enumerate(s):
        if q:
            if e:
                e=False
            elif c=="\\":
                e=True
            elif c==q:
                q=""
        elif c in"\"'":
            q=c
        elif c==p and(d==0 or p=="#"):
            r.append(s[j:i].strip())
            j=i+1
            if p=="#":
                return r
        elif c=="(":
            d+=1
        elif c==")":
            d-=1
            if d<0:
                raise ValueError("parenthesis")
    if q or d:
        raise ValueError("unclosed")
    r.append(s[j:].strip())
    return r


def calc(s,d):
    def replace(m):
        t=m.group()
        if t.startswith("'"):
            v=ast.literal_eval(t)
            if len(v)!=1:
                raise ValueError("character")
            return str(ord(v))
        if t[0].isdigit():
            b=10
            if t.lower().startswith(("0x","0b")):
                b=0
            return str(int(t,b))
        return"("+str(d[t])+")"

    def walk(t):
        if isinstance(t,ast.Constant)and type(t.value)is int:
            return t.value
        if isinstance(t,ast.UnaryOp):
            v=walk(t.operand)
            if isinstance(t.op,ast.UAdd):
                return v
            if isinstance(t.op,ast.USub):
                return-v
            if isinstance(t.op,ast.Invert):
                return~v
        if isinstance(t,ast.BinOp):
            a,b=walk(t.left),walk(t.right)
            if isinstance(t.op,ast.Add):
                return a+b
            if isinstance(t.op,ast.Sub):
                return a-b
            if isinstance(t.op,ast.Mult):
                return a*b
            if isinstance(t.op,(ast.Div,ast.FloorDiv,ast.Mod)):
                if b==0:
                    raise ValueError("division by zero")
                q=abs(a)//abs(b)
                if(a<0)!=(b<0):
                    q=-q
                if isinstance(t.op,ast.Mod):
                    return a-q*b
                return q
            if isinstance(t.op,(ast.LShift,ast.RShift)):
                if b<0:
                    raise ValueError("shift")
                if isinstance(t.op,ast.LShift):
                    return a<<b
                return a>>b
            if isinstance(t.op,ast.BitAnd):
                return a&b
            if isinstance(t.op,ast.BitOr):
                return a|b
            if isinstance(t.op,ast.BitXor):
                return a^b
        raise ValueError("expression: "+s)

    try:
        return walk(ast.parse(K.sub(replace,s),mode="eval").body)
    except SyntaxError:
        raise ValueError("expression: "+s)from None


def parse(x):
    r=[]
    for n,t in enumerate(x.splitlines(),1):
        try:
            s=split(t,"#")[0]
            b=[]
            while True:
                m=re.match("("+P+r")\s*:",s)
                if not m:
                    break
                b.append(m[1])
                s=s[m.end():].strip()
            o,a="",[]
            if s:
                z=s.split(None,1)
                o=z[0].lower()
                if len(z)==2:
                    a=split(z[1],",")
                    if any(not v for v in a):
                        raise ValueError("operand")
            r.append((n,t,b,o,a))
        except ValueError as e:
            raise ValueError(f"line {n}: {e}")from None
    return r


def string(s):
    if not s.startswith('"')or not s.endswith('"'):
        raise ValueError("string")
    try:
        v=ast.literal_eval(s)
    except(SyntaxError,ValueError):
        raise ValueError("string: "+s)from None
    if not isinstance(v,str):
        raise ValueError("string: "+s)
    return v.encode("utf-8")


def expand(o,a,p,d):
    if o=="li":
        n=check(calc(a[1],d),-(1<<31),(1<<32)-1)
        if n>=1<<31:
            n-=1<<32
        if-2048<=n<=2047:
            return[("addi",[a[0],"zero",str(n)])]
        h=(n+0x800)>>12
        l=n-(h<<12)
        return[("lui",[a[0],str(h&0xFFFFF)]),
                ("addi",[a[0],a[0],str(l)])]
    if o=="la":
        n=check(calc(a[1],d),0,0xFFFFFFFF)-p
        h=(n+0x800)>>12
        l=n-(h<<12)
        return[("auipc",[a[0],str(h&0xFFFFF)]),
                ("addi",[a[0],a[0],str(l)])]
    if o in("mv","not","neg"):
        if o=="mv":
            return[("addi",[a[0],a[1],"0"])]
        if o=="not":
            return[("xori",[a[0],a[1],"-1"])]
        return[("sub",[a[0],"zero",a[1]])]
    if o=="nop":
        return[("addi",["zero","zero","0"])]
    if o=="ret":
        return[("jalr",["zero","0(ra)"])]
    if o=="jr":
        return[("jalr",["zero","0("+a[0]+")"])]
    if o in("j","call"):
        r="ra"
        if o=="j":
            r="zero"
        return[("jal",[r,a[0]])]
    if o=="jal"and len(a)==1:
        return[("jal",["ra",a[0]])]
    if o in("beqz","bnez","bltz","bgtz"):
        b={"beqz":"beq","bnez":"bne","bltz":"blt","bgtz":"blt"}[o]
        if o=="bgtz":
            return[(b,["zero",a[0],a[1]])]
        return[(b,[a[0],"zero",a[1]])]
    if o in("bgt","ble","bgtu","bleu"):
        b={"bgt":"blt","ble":"bge","bgtu":"bltu","bleu":"bgeu"}[o]
        return[(b,[a[1],a[0],a[2]])]
    if o=="csrr":
        return[("csrrs",[a[0],a[1],"zero"])]
    if o in("csrw","csrs","csrsi","csrci"):
        b={"csrw":"csrrw","csrs":"csrrs","csrsi":"csrrsi","csrci":"csrrci"}[o]
        return[(b,["zero",a[0],a[1]])]
    return[(o,a)]


def memory(s,d):
    m=re.fullmatch(r"(.*)\(\s*([A-Za-z0-9]+)\s*\)",s)
    if not m:
        raise ValueError("memory: "+s)
    n=calc(m[1].strip()or"0",d)
    return check(n,-2048,2047),reg(m[2])


def offset(s,p,d,b):
    n=calc(s,d)
    if any(re.fullmatch(P,t)for t in K.findall(s)):
        n-=p
    check(n,-(1<<(b-1)),(1<<(b-1))-2)
    if n%2:
        raise ValueError("odd offset")
    return n&((1<<b)-1)


def encode(o,a,p,d):
    if o in F:
        return F[o]
    if o in A:
        f,g=A[o]
        return g<<25|reg(a[2])<<20|reg(a[1])<<15|f<<12|reg(a[0])<<7|0x33
    if o in I or o in("slli","srli","srai"):
        n=calc(a[2],d)
        if o in I:
            check(n,-2048,2047)
            f=I[o]
        else:
            check(n,0,31)
            f=5
            if o=="slli":
                f=1
            if o=="srai":
                n|=0x400
        return(n&0xFFF)<<20|reg(a[1])<<15|f<<12|reg(a[0])<<7|0x13
    if o in L or o=="jalr":
        if o=="jalr"and len(a)==3:
            n=check(calc(a[2],d),-2048,2047)
            r=reg(a[1])
        else:
            n,r=memory(a[1],d)
        c,f=0x67,0
        if o in L:
            c,f=3,L[o]
        return(n&0xFFF)<<20|r<<15|f<<12|reg(a[0])<<7|c
    if o in S:
        n,r=memory(a[1],d)
        n&=0xFFF
        return(n>>5)<<25|reg(a[0])<<20|r<<15|S[o]<<12|(n&31)<<7|0x23
    if o in B:
        n=offset(a[2],p,d,13)
        m=(n>>12)<<31|((n>>5)&63)<<25|((n>>1)&15)<<8|((n>>11)&1)<<7
        return m|reg(a[1])<<20|reg(a[0])<<15|B[o]<<12|0x63
    if o in("lui","auipc"):
        n=check(calc(a[1],d),-(1<<19),(1<<20)-1)
        c=0x37
        if o=="auipc":
            c=0x17
        return(n&0xFFFFF)<<12|reg(a[0])<<7|c
    if o=="jal":
        n=offset(a[1],p,d,21)
        m=(n>>20)<<31|((n>>1)&1023)<<21|((n>>11)&1)<<20|((n>>12)&255)<<12
        return m|reg(a[0])<<7|0x6F
    if o in J:
        n=C.get(a[1])
        if n is None:
            n=calc(a[1],d)
        check(n,0,4095)
        if o.endswith("i"):
            r=check(calc(a[2],d),0,31)
        else:
            r=reg(a[2])
        return n<<20|r<<15|J[o]<<12|reg(a[0])<<7|0x73
    raise ValueError("instruction: "+o)


def assemble(x):
    r=parse(x)
    y={"TEXT_START":T,"_stack_top":0x40000}
    k={s:"="for s in y}
    E={}
    g=set()
    D=set(y)|{"_data_start","_bss_start","_bss_end"}

    for l,t,b,o,a in r:
        try:
            j=list(b)
            if o==".equ":
                if len(a)!=2 or not re.fullmatch(P,a[0]):
                    raise ValueError(".equ")
                j.append(a[0])
                E[a[0]]=(a[1],l)
            if o in(".globl",".global"):
                if not a or any(not re.fullmatch(P,s)for s in a):
                    raise ValueError("global")
                g.update(a)
            for s in j:
                if s in D:
                    raise ValueError("duplicate: "+s)
                D.add(s)
        except ValueError as e:
            raise ValueError(f"line {l}: {e}")from None


    U=dict(E)
    while U:
        V=[]
        for s,(f,l)in U.items():
            try:
                y[s]=calc(f,y)
                k[s]="="
                V.append(s)
            except KeyError:
                continue
            except ValueError as e:
                raise ValueError(f"line {l}: {e}")from None
        if not V:
            break
        for s in V:
            del U[s]

    B={".text":T,".data":T,".bss":T}
    H=None
    Z=set()

    for h in range(len(r)+16):
        z={s:0 for s in B}
        c=".text"
        Y=[]
        u=dict(y)
        for l,t,b,o,a in r:
            try:
                for s in b:
                    u[s]=B[c]+z[c]
                    k[s]=c[1].upper()
                if o in B:
                    if a:
                        raise ValueError(o+" operands")
                    c=o
                p=B[c]+z[c]
                n=0
                if not o or o in B or o in(".globl",".global"):
                    pass
                elif o==".equ":
                    try:
                        u[a[0]]=calc(a[1],u)
                        k[a[0]]="="
                    except KeyError:
                        pass
                elif o in(".align",".space"):
                    if len(a)!=1:
                        raise ValueError(o+" operands")
                    n=calc(a[0],u)
                    if o==".align":
                        check(n,0,31)
                        n=(-p)%(1<<n)
                    else:
                        check(n,0,0xFFFFFFFF)
                elif o in(".byte",".half",".word",".ascii",".asciz"):
                    if c==".bss":
                        raise ValueError(".bss data")
                    if not a:
                        raise ValueError(o+" operands")
                    if o in(".ascii",".asciz"):
                        for s in a:
                            n+=len(string(s))+(o==".asciz")
                    else:
                        n={".byte":1,".half":2,".word":4}[o]*len(a)
                elif o in Q:
                    if c!=".text":
                        raise ValueError("section")
                    if len(a)not in Q[o]:
                        raise ValueError(o+" operands")
                    n=4
                    if o=="la":
                        n=8
                    elif o=="li":
                        try:
                            n=4*len(expand(o,a,p,u))
                        except KeyError:
                            n=8
                else:
                    raise ValueError("unknown: "+o)
                Y.append((c,z[c],n))
                z[c]+=n
                check(B[c]+z[c],T,1<<32)
            except KeyError as e:
                raise ValueError(f"line {l}: symbol {e.args[0]}")from None
            except ValueError as e:
                raise ValueError(f"line {l}: {e}")from None

        B[".data"]=(T+z[".text"]+15)&~15
        B[".bss"]=(B[".data"]+z[".data"]+15)&~15
        u.update({"_data_start":B[".data"],"_bss_start":B[".bss"],
                        "_bss_end":B[".bss"]+z[".bss"]})
        k.update({"_data_start":"D","_bss_start":"B","_bss_end":"B"})
        A=(tuple(sorted(u.items())),tuple(Y),tuple(B.values()))
        y=u
        if A==H:
            break
        if A in Z:
            raise ValueError("layout cycle")
        Z.add(A)
        H=A
    else:
        raise ValueError("layout")

    for s,(f,l)in E.items():
        try:
            if calc(f,y)!=y[s]:
                raise ValueError("constant")
        except KeyError as e:
            raise ValueError(f"line {l}: symbol {e.args[0]}")from None
    for s in g:
        if s not in y:
            raise ValueError("global: "+s)

    C=B[".data"]+z[".data"]
    check(B[".bss"]+z[".bss"],T,1<<32)
    d=bytearray(C-T)
    L=[]
    for R,M in zip(r,Y):
        l,t,b,o,a=R
        c,m,n=M
        p=B[c]+m
        try:
            if not n:
                continue
            if c==".bss":
                L.append((p,f"{'[reserve '+str(n)+']':>12}  {t.strip()}"))
                continue
            q=bytearray()
            if o in Q:
                if p%4:
                    raise ValueError("alignment")
                for O,G in expand(o,a,p,y):
                    W=encode(O,G,p+len(q),y)
                    q+=W.to_bytes(4,"little")
            elif o in(".byte",".half",".word"):
                N={".byte":1,".half":2,".word":4}[o]
                if p%N:
                    raise ValueError(o+" alignment")
                J=N*8
                for s in a:
                    v=check(calc(s,y),-(1<<(J-1)),(1<<J)-1)
                    q+=(v&((1<<J)-1)).to_bytes(N,"little")
            elif o in(".ascii",".asciz"):
                for s in a:
                    q+=string(s)
                    if o==".asciz":
                        q.append(0)
            else:
                q=bytearray(n)
            if len(q)!=n:
                raise ValueError("size")
            d[p-T:p-T+n]=q
            for i in range(0,n,4):
                F=q[i:i+4]
                if o in Q:
                    I=f"{int.from_bytes(F,'little'):08X}"
                else:
                    I=F.hex(" ").upper()
                S=""
                if i==0:
                    S=t.strip()
                L.append((p+i,f"{I:>12}  {S}"))
        except KeyError as e:
            raise ValueError(f"line {l}: symbol {e.args[0]}")from None
        except ValueError as e:
            raise ValueError(f"line {l}: {e}")from None

    X=B[".data"]-T-z[".text"]
    if X:
        L.append((T+z[".text"],f"{'[zero '+str(X)+']':>12}  .data 정렬"))
    K=[f"{p:08X}  {I}" for p,I in sorted(L,key=lambda v:v[0])]
    K+=["","SYMBOLS"]
    for s in sorted(y):
        w=""
        if s in g:
            w=" G"
        K.append(f"{s:<24} {y[s]&0xFFFFFFFF:08X} {k[s]}{w}")
    return bytes(d),"\n".join(K)+"\n",y


if len(sys.argv)!=2:
    print("usage: python assembler.py file.s",file=sys.stderr)
    sys.exit(1)
p=Path(sys.argv[1])
if p.suffix.lower()!=".s":
    print(".s required",file=sys.stderr)
    sys.exit(1)
try:
    d,l,s=assemble(p.read_text(encoding="utf-8-sig"))
    p.with_suffix(".bin").write_bytes(d)
    p.with_suffix(".lst").write_text(l,encoding="utf-8")
except(OSError,UnicodeError,ValueError)as e:
    print(f"error: {e}",file=sys.stderr)
    sys.exit(1)
print(f"{p.with_suffix('.bin')} ({len(d)} bytes)")
print(p.with_suffix(".lst"))
