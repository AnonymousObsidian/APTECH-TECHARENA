// Certificates, badges and branding. Made by Eclipxor.
const save=(url,name)=>{const a=document.createElement('a');a.href=url;a.download=name;a.click()};
const post=async d=>(await fetch('/api',{method:'POST',body:JSON.stringify(d)})).json();
const certStyle=async()=>(await post({action:'x_cert'})).cert;
let brand={institute:'Aptech Learning',portal:'APTECH TECHARENA'};
function applyBrand(){document.title=brand.portal;const h=document.querySelector('header');h.querySelector('b').textContent=brand.portal;h.querySelector('img').alt=brand.institute;h.querySelector('img').src='/logo.png?'+Date.now()}
certStyle().then(c=>{brand={institute:c.institute,portal:c.portal};applyBrand()});
async function drawCert(c,title,name,award,lines){
  const v=document.createElement('canvas');v.width=1600;v.height=1130;const g=v.getContext('2d'),logo=new Image();logo.src='/logo.png';await logo.decode();
  const txt=(t,y,size,color=c.border,style='',x=800,w=1300)=>{g.fillStyle=color;g.font=`${style} ${size}px Georgia,"Times New Roman",serif`;g.textAlign='center';g.fillText(t,x,y,w)};
  const rect=(m,width,color)=>{g.strokeStyle=color;g.lineWidth=width;g.strokeRect(m,m,1600-2*m,1130-2*m)};
  const bar=(x,y,w,h,color)=>{g.fillStyle=color;g.fillRect(x,y,w,h)};
  bar(0,0,1600,1130,'#fffdf7');rect(28,26,c.border);rect(56,5,c.accent);rect(70,1.5,c.border);
  for(const[x,y,a,b]of[[70,70,1,1],[1530,70,-1,1],[70,1060,1,-1],[1530,1060,-1,-1]]){g.fillStyle=c.accent;g.beginPath();g.moveTo(x,y);g.lineTo(x+a*110,y);g.lineTo(x,y+b*110);g.fill()}
  const s=Math.min(360/logo.width,150/logo.height);g.drawImage(logo,800-logo.width*s/2,100,logo.width*s,logo.height*s);
  txt(c.institute.toUpperCase(),292,26,'#555','bold');txt(title,375,64,c.border,'bold');bar(640,402,320,3,c.accent);
  txt(c.line,465,28,'#555','italic');txt(name,555,76,c.border,'italic bold');bar(400,580,800,1.5,'#999');
  txt(award,648,44,'#8a5a00','bold');lines.forEach((t,i)=>txt(t,708+i*40,25,'#333'));
  for(const d of[-1,1]){g.fillStyle=c.border;g.beginPath();g.moveTo(800,915);g.lineTo(800+d*70,1018);g.lineTo(800+d*35,1003);g.lineTo(800+d*12,1028);g.fill()}
  for(const[r,color]of[[82,c.accent],[68,c.border],[58,c.accent],[54,'#fffdf7']]){g.fillStyle=color;g.beginPath();g.arc(800,905,r,0,7);g.fill()}
  txt('★',907,44,c.accent);txt(c.portal,937,13,c.border,'bold',800,96);
  for(const[x,label,who]of[[360,c.sign1,c.name1],[1240,c.sign2,c.name2]]){bar(x-180,960,360,2,c.border);txt(who,945,34,c.border,'italic',x,360);txt(label,998,24,'#333','',x,360)}
  txt(c.portal+'  |  Made by Eclipxor',1050,18,'#777');return v.toDataURL('image/png')}
function badge(label,sub){const v=document.createElement('canvas');v.width=v.height=600;const g=v.getContext('2d');
  const color={Gold:'#c99700',Silver:'#8d99a8',Bronze:'#a9662d',Participant:'#2456c9'}[label];
  const disc=(r,f)=>{g.fillStyle=f;g.beginPath();g.arc(300,300,r,0,7);g.fill()};disc(290,color);disc(260,'#fffdf7');disc(248,color);disc(236,'#0d1b47');
  g.textAlign='center';const t=(s,y,size,f='#fff')=>{g.fillStyle=f;g.font=`bold ${size}px Georgia,serif`;g.fillText(s,300,y,390)};
  t('★ ★ ★',175,44,color);t(brand.institute.toUpperCase(),240,26);t(label.toUpperCase(),330,66,color);t(sub,390,28);t(brand.portal,450,26,'#fdb017');return v.toDataURL('image/png')}
function brandCard(){document.getElementById('brand')?.remove();app.insertAdjacentHTML('beforeend',`<div class="card" id="brand"><h2>🏛️ Institute branding</h2>Institute name<input id="binst" maxlength="60" value="${esc(brand.institute)}">Portal name<input id="bport" maxlength="40" value="${esc(brand.portal)}">New logo (PNG or JPG, under 1 MB)<input id="blogo" type="file" accept="image/png,image/jpeg"><button onclick="saveBrand()">Save branding</button> <button onclick="saveBrand(true)">Restore original logo</button></div>`)}
async function saveBrand(reset){const f=document.getElementById('blogo').files[0];if(f&&f.size>1e6)return alert('Logo must be under 1 MB.');
  const logo=f&&!reset?await new Promise(ok=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.readAsDataURL(f)}):'';
  const r=await post({action:'x_savebrand',token:sessionStorage.token,institute:document.getElementById('binst').value,portal:document.getElementById('bport').value,logo,reset:!!reset});
  if(r.error)return alert(r.error);brand=r.brand;applyBrand();brandCard();alert('Branding saved.')}
