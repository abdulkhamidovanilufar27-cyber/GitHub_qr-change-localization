
"""Two- or three-page A4 documents with one QR code carrying the real control data."""
import os,sys,json,re,random
os.environ["OMP_THREAD_LIMIT"]="1"; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,cv2,segno,zxingcpp; cv2.setNumThreads(1)
from PIL import Image,ImageDraw,ImageFont
import gen_docs as G,payload as PL
KEY=b"demo-key-for-the-experiment-only"; BQR=2200
MORE="""Исполнитель обеспечивает бесперебойную работу оборудования в течение всего гарантийного периода.
Заказчик предоставляет исполнителю доступ в помещения, необходимые для проведения работ.
Техническая документация передается заказчику одновременно с завершением каждого этапа.
Обнаруженные недостатки устраняются исполнителем за собственный счет в согласованный срок.
Инвентаризация имущества проводится ежегодно специально созданной рабочей группой.
Сотрудники проходят обязательный инструктаж перед началом выполнения порученных заданий.
Сведения о движении материалов ежедневно вносятся в электронный журнал учета.
Руководитель подразделения утверждает график работ и контролирует его соблюдение.
Помещение архива оборудуется системой вентиляции и средствами пожаротушения.
Запросы сторонних организаций рассматриваются юридическим отделом в порядке очередности.
Перевозка грузов осуществляется транспортом поставщика с соблюдением правил безопасности.
Упаковка товара должна исключать его повреждение при хранении и транспортировке.
Поставщик гарантирует соответствие продукции техническим условиям и стандартам качества.
Приемка товара по количеству производится в присутствии представителей обеих сторон.
Расчеты между сторонами выполняются в безналичной форме через обслуживающий банк.
Бухгалтерия проверяет правильность оформления первичных документов перед их оплатой.
Отдел кадров хранит личные дела работников в закрытых металлических шкафах.
Программное обеспечение обновляется системным администратором в нерабочее время.
Резервное копирование баз данных выполняется автоматически каждую ночь.
Пользователи обязаны менять пароли и не сообщать их посторонним лицам.
Служебные помещения сдаются под охрану после окончания рабочего дня.
Выдача ключей фиксируется дежурным сотрудником в специальном журнале.
Закупка расходных материалов осуществляется на основании заявок структурных подразделений.
Списание непригодного имущества оформляется отдельным решением постоянной комиссии.
Обучение персонала проводится по программе, согласованной с профильным отделом.
Экспертная группа готовит заключение и передает его председателю собрания.
Уведомление считается полученным, если оно доставлено заказным письмом или курьером.
Стороны вправе расторгнуть соглашение досрочно, предупредив об этом партнера заранее.
Форма отчетности разрабатывается финансовой службой и утверждается приказом директора.
Измерительные приборы подлежат регулярной поверке в аккредитованной лаборатории.
Гарантийное обслуживание включает диагностику, настройку и замену неисправных узлов.
Исходные данные для расчетов предоставляются заказчиком в электронном виде.
Промежуточные результаты обсуждаются на совместных совещаниях рабочей группы.
Протокол совещания подписывает секретарь и направляет всем участникам обсуждения.
Ремонт помещений планируется с учетом сезонных условий и загрузки персонала.
Нормы расхода топлива пересматриваются после завершения отопительного сезона.
Страхование груза оформляет отправитель до начала погрузочных работ.
Хранение печатей и штампов поручается заведующему канцелярией под личную подпись.
Внешние носители информации проверяются антивирусной программой перед использованием.
Проектная группа ведет переписку через корпоративную электронную почту.""".split("\n")
CRIT=["Этап работ завершается до {DATE}, его стоимость составляет {AMT} сум, ответственный исполнитель {NAME}.",
"Дополнительное соглашение № {NUM} от {DATE} увеличивает общую сумму на {AMT} сум.",
"Представитель организации {ORG} гражданин {NAME} действует на основании доверенности № {NUM} от {DATE}.",
"По счету № {NUM} перечислено {AMT} сум, платеж подтвержден {DATE}."]
def fill(r,s,p):
    old=G.TPL,G.BODY
    out=[]
    for w in s.split():
        m=re.match(r"\{(\w+)\}(.*)",w)
        if not m: out.append([w,"body",p]); continue
        c,t=m.groups()
        if c=="AMT": out.append([G.ramt(r)+t,"amount",p])
        elif c=="DATE": out.append([G.rdate(r)+t,"date",p])
        elif c=="NUM": out.append([f"{r.randint(10,999)}/{r.randint(10,99)}"+t,"number",p])
        elif c=="ORG": out.append([r.choice(G.ORG)+t,"name",p])
        else: out+=[[r.choice(G.SUR),"name",p],[r.choice(G.INI)+t,"name",p]]
    return out
def make(seed):
    r=random.Random(seed); k=r.choice(list(G.TPL)); mid=r.sample(G.BODY+MORE,r.randint(38,56))+[r.choice(CRIT) for _ in range(r.randint(3,6))]; r.shuffle(mid)
    par=[[s] for s in G.TPL[k][:3]]+[mid[i:i+3] for i in range(0,len(mid),3)]+[[s] for s in G.TPL[k][3:]]
    return [t for p,ss in enumerate(par) for s in ss for t in fill(r,s,p)]
W,H=1654,2339
def render(toks,pay):
    f=ImageFont.truetype(G.F,int(12/72*200)); lh=int(f.size*1.3); q=segno.make(pay,error="m",mode="byte",micro=False); m=np.array(list(q.matrix),np.uint8)
    m=np.kron(255*(1-m),np.ones((5,5),np.uint8)).astype(np.uint8); pages=[]; lim=H-150
    im=Image.new("L",(W,H),255); d=ImageDraw.Draw(im); sp=d.textlength(" ",f); x,y,p=170,130,0
    def nl(y):
        nonlocal im,d
        y+=lh
        if y+lh>lim: pages.append([np.array(im),y+4]); im=Image.new("L",(W,H),255); d=ImageDraw.Draw(im); y=130
        return y
    for w,c,pp in toks:
        if pp!=p: x=170; y=nl(y)+4; p=pp
        l=d.textlength(w,f)
        if x+l>W-110: x=170; y=nl(y)
        d.text((x,y),w,font=f,fill=15); x+=l+sp
    end=y+lh+6
    if end+m.shape[0]+60>H: pages.append([np.array(im),end]); im=Image.new("L",(W,H),255); end=20
    a=np.array(im); y0=H-m.shape[0]-90; a[y0:y0+m.shape[0],W-m.shape[1]-120:W-120]=m; pages.append([a,end]); return pages,q.version
def proc(img,end,l,seed,qr):
    s=G.scan(img,l,seed); sc=G.LEV[l][0]; o=([],[]) if end<100 else G.two_pass(s,end+22,sc); pay=None
    if qr:
        for z in (2,3,1.5):
            try:
                for b in zxingcpp.read_barcodes(cv2.resize(s,None,fx=z,fy=z,interpolation=3)):
                    if len(b.bytes)>60: pay=b.bytes.hex()
            except ValueError: pass
            if pay: break
    return o,pay
def job(a):
    d,l=a; t=make(d); att=G.ATT[d%5]; x,pos=G.tamper(t,d,att); pay=PL.build(t,BQR,KEY,d)
    P0,ver=render(t,pay); P1,_=render(x,pay); out=[]; base=None
    for v,P in ((0,P0),(1,P1)):
        O=[]
        for k,(im,end) in enumerate(P):
            last=k==len(P)-1
            if v and k<len(P0) and np.array_equal(im,P0[k][0]): O.append(base[k])
            else: O.append(proc(im,end,l,d*100+v*10+k,last))
        if not v: base=O
        off=lambda j:[[w,c,X,Y+10000*k,ww,hh] for k,(o,_) in enumerate(O) for w,c,X,Y,ww,hh in o[j]]
        out.append(dict(doc=d,tam=v,lev=l,att=att,pos=pos if v else -1,ref=t,cur=x[pos][0] if v else "",pay=O[-1][1],qr=O[-1][1]==pay.hex(),ver=ver,npay=len(pay),pages=len(P),o1=off(0),o2=off(1)))
    return out
if __name__=="__main__":
    from multiprocessing import Pool
    a,b,o=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
    with Pool(2) as p,open(o,"w") as f:
        for rr in p.imap(job,[(d,l) for d in range(a,b) for l in ("past","orta")]):
            for r in rr: f.write(json.dumps(r,ensure_ascii=False)+"\n")
            f.flush()
