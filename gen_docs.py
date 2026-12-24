
"""Synthetic Russian business documents, tampering, print-scan degradation, OCR (2 passes)."""
import random, re, numpy as np, cv2, segno, pytesseract, os
from PIL import Image, ImageDraw, ImageFont
F="/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SUR="Каримов Рахимов Юсупов Алиев Саидов Назаров Турсунов Хасанов Исмаилов Кадыров Ахмедов Мирзаев Собиров Усманов Петров Соколов Лебедев Морозов Волков Зайцев".split()
INI="А.Б. Ш.Р. Д.К. М.Т. Р.А. Н.С. И.В. О.Х. Б.Ф. С.М.".split()
ORG="Альфа Вектор Горизонт Меридиан Орион Прогресс Сатурн Техносервис Универсал Энергия".split()
MON=None
TPL={
"contract":[
"Договор № {NUM} от {DATE}",
"Общество с ограниченной ответственностью {ORG} в лице директора {NAME} и общество {ORG} в лице директора {NAME} заключили настоящий договор о нижеследующем.",
"Исполнитель обязуется оказать услуги, а заказчик обязуется принять и оплатить их на сумму {AMT} сум.",
"Срок оказания услуг по договору установлен до {DATE} включительно.",
"Аванс в размере {AMT} сум перечисляется не позднее {DATE} на расчетный счет исполнителя."],
"order":[
"Приказ № {NUM} от {DATE}",
"В целях организации работы и на основании служебной записки руководителя отдела {NAME} приказываю выполнить следующие мероприятия.",
"Назначить ответственным за хранение документов сотрудника {NAME} с {DATE} по {DATE} включительно.",
"Выделить на проведение работ средства в размере {AMT} сум из бюджета организации.",
"Контроль за исполнением приказа возложить на заместителя директора {NAME} и представить отчет до {DATE}."],
"act":[
"Акт приема и передачи № {NUM} от {DATE}",
"Комиссия в составе председателя {NAME} и члена комиссии {NAME} составила настоящий акт о передаче оборудования.",
"Общая стоимость переданного оборудования составляет {AMT} сум согласно накладной № {NUM} от {DATE}.",
"Оборудование принято в исправном состоянии, претензий по качеству стороны не имеют.",
"Остаточная стоимость имущества на дату передачи составляет {AMT} сум."]}
BODY=[
"Стороны несут ответственность за неисполнение своих обязательств в соответствии с действующим законодательством.",
"Все изменения и дополнения действительны только в письменной форме и подписываются уполномоченными лицами.",
"Настоящий документ составлен в двух экземплярах, имеющих одинаковую юридическую силу.",
"Споры решаются путем переговоров, а при отсутствии согласия рассматриваются в суде.",
"Работы выполняются в рабочее время с соблюдением требований охраны труда и пожарной безопасности.",
"Передача сведений третьим лицам допускается только с письменного согласия другой стороны.",
"Документ регистрируется в системе электронного документооборота и хранится в архиве организации.",
"Ответственное лицо обязано своевременно уведомить руководство о возникновении непредвиденных обстоятельств.",
"Приложения являются неотъемлемой частью документа и предоставляются вместе с основным текстом.",
"Проверка качества выполняется комиссией в течение десяти рабочих дней после получения уведомления.",
"Расходы на доставку и установку оборудования оплачиваются отдельно по согласованию сторон.",
"При нарушении установленных сроков начисляется пеня за каждый день просрочки платежа.",
"Копии документов заверяются печатью организации и подписью ответственного сотрудника.",
"Доступ к материалам предоставляется работникам, включенным в утвержденный список.",
"Результаты работ оформляются отчетом и передаются заказчику в установленном порядке.",
"Стороны обязуются сохранять конфиденциальность полученной информации в течение трех лет.",
"Обязательства считаются выполненными после подписания итогового документа обеими сторонами.",
"Замена исполнителя возможна только после предварительного согласования с руководителем подразделения."]
VOC=sorted({w.strip('.,').lower() for s in BODY for w in s.split() if len(w.strip('.,'))>5})
def rdate(r): return f"{r.randint(1,28):02d}.{r.randint(1,12):02d}.{r.randint(2024,2027)}"
def ramt(r):
    v=r.choice([r.randint(100,999)*1000,r.randint(1000,99999)*1000,r.randint(100000,999999)*1000]); return f"{v:,}".replace(","," ")
def make(seed):
    r=random.Random(seed); kind=r.choice(list(TPL)); paras=TPL[kind][:3]+r.sample(BODY,r.randint(7,9))+TPL[kind][3:]
    toks=[]
    for p,s in enumerate(paras):
        for w in s.split():
            m=re.match(r"\{(\w+)\}(.*)",w)
            if not m: toks.append([w,"body",p]); continue
            c,t=m.groups()
            if c=="AMT": toks.append([ramt(r)+t,"amount",p])
            elif c=="DATE": toks.append([rdate(r)+t,"date",p])
            elif c=="NUM": toks.append([f"{r.randint(10,999)}/{r.randint(10,99)}"+t,"number",p])
            elif c=="ORG": toks.append([r.choice(ORG)+t,"name",p])
            else: toks+= [[r.choice(SUR),"name",p],[r.choice(INI)+t,"name",p]]
    return toks
ATT=["amount","date","name","number","body"]
def tamper(toks,seed,att):
    r=random.Random(seed*7+1); T=[t[:] for t in toks]
    idx=[i for i,t in enumerate(T) if t[1]==att and (att!="name" or len(t[0])>4 and "." not in t[0][:3]) and (att!="body" or len(t[0].strip('.,'))>5)]
    i=r.choice(idx); w=T[i][0]
    if att in("amount","date","number"):
        pos=[k for k,ch in enumerate(w) if ch.isdigit()]
        if att=="amount": pos=[k for k in pos if k<w.index(" ")+0 or w[k]!="0"] or pos
        if att=="date": pos=[1,4,9]
        k=r.choice(pos); 
        ch=r.choice([d for d in ("0123456789" if k else "123456789") if d!=w[k]]); T[i][0]=w[:k]+ch+w[k+1:]
    elif att=="name":
        pool=SUR if w.strip('.,') in SUR else ORG
        T[i][0]=r.choice([s for s in pool if s!=w.strip('.,')])
    else:
        core=w.strip('.,'); T[i][0]=r.choice([v for v in VOC if v!=core.lower()])+w[len(core):]
    return T,i
def render(toks,payload,dpi=200):
    W,H=int(148/25.4*dpi)+260,int(210/25.4*dpi)+260
    im=Image.new("L",(W,H),255); d=ImageDraw.Draw(im); f=ImageFont.truetype(F,int(12/72*dpi)); sp=d.textlength(" ",f)
    x0=110; x=x0; y=90; lh=int(f.size*1.32); p=0
    for w,c,pp in toks:
        if pp!=p: x=x0; y+=lh+6; p=pp
        l=d.textlength(w,f)
        if x+l>W-90: x=x0; y+=lh
        d.text((x,y),w,font=f,fill=15); x+=l+sp
    a=np.array(im); q=segno.make(payload,error="m",mode="byte",micro=False)
    m=np.array(list(q.matrix),np.uint8); s=5; m=np.kron(255*(1-m),np.ones((s,s),np.uint8)).astype(np.uint8)
    y0=H-m.shape[0]-60; assert y+lh<y0-10,(y,y0)
    a[y0:y0+m.shape[0],W-m.shape[1]-90:W-90]=m
    return a,q.version,y0
LEV={"past":(.75,.75,10,.5,70),"orta":(.60,.92,17,.8,45),"kuchli":(.54,.97,19,.8,42)}
def scan(a,lev,seed):
    sc,bl,ns,rot,jq=LEV[lev]; g=np.random.default_rng(seed); h,w=a.shape
    M=cv2.getRotationMatrix2D((w/2,h/2),g.uniform(-rot,rot),1); b=cv2.warpAffine(a,M,(w,h),flags=cv2.INTER_CUBIC,borderValue=255)
    b=cv2.resize(b,None,fx=sc,fy=sc,interpolation=cv2.INTER_AREA); b=cv2.GaussianBlur(b,(0,0),bl*(.6+.4*g.random()))
    ramp=np.linspace(0,g.uniform(-25,0),b.shape[1])[None]; b=30+b*.82+ramp+g.normal(0,ns,b.shape)
    b=np.clip(b,0,255).astype(np.uint8); return cv2.imdecode(cv2.imencode(".jpg",b,[1,jq])[1],0)
def ocr(img):
    d=pytesseract.image_to_data(img,lang="rus",config="--psm 6 --oem 1",output_type=pytesseract.Output.DICT)
    return [[t,float(c),x,y,w,h] for t,c,x,y,w,h in zip(d["text"],d["conf"],d["left"],d["top"],d["width"],d["height"]) if t.strip()]
def two_pass(s,ytext,sc):
    s=s[:int(ytext*sc)]
    p1=cv2.resize(s,None,fx=1/sc,fy=1/sc,interpolation=cv2.INTER_CUBIC)
    p2=cv2.resize(cv2.medianBlur(s,3) if sc>.9 else cv2.GaussianBlur(s,(0,0),.7),None,fx=1.5/sc,fy=1.5/sc,interpolation=cv2.INTER_CUBIC)
    o1=ocr(p1); o2=[[t,c,x/1.5,y/1.5,w/1.5,h/1.5] for t,c,x,y,w,h in ocr(p2)]
    return o1,o2
