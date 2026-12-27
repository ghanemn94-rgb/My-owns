// وجه المضرب والشعار على الأرض والزجاج، من ملف الشعار نفسه. شغله من مجلد PADEL_3D: node …/tools/court3d/art.js
const {chromium}=require('playwright');const fs=require('fs');(async()=>{fs.mkdirSync('art',{recursive:true});const b=await chromium.launch();const logo=fs.readFileSync(require('path').join(__dirname,'../../web/static/brand/logo.svg'),'utf8');
const word=(ink,ball,seam)=>logo.replace('color="#2A0F33"',`color="${ink}"`).replace('fill="#DDF23F"',`fill="${ball}"`).replace('stroke="#2A0F33" stroke-width="2.6"',`stroke="${seam}" stroke-width="2.6"`);
const G=`M58.87 9.40A35 35 0 1 0 69.94 32.87H58.70A23.8 23.8 0 1 1 51.23 17.59Z`;
async function shot(html,w,h,out,clear=true){const p=await b.newPage({viewport:{width:w,height:h}});await p.setContent(`<style>*{margin:0}svg{display:block}</style>${html}`);await p.screenshot({path:out,omitBackground:clear});await p.close()}
// وجه المضرب: 28×36 سم، 80 بكسل للسنتي. z من -0.01 إلى 0.35
const W=2240,H=2880,cm=80,X=x=>W/2+x*cm,Z=z=>H-(z+1)*cm;
const face=(ball,op)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}"><defs><linearGradient id="g" x1="0" y1="0" x2=".35" y2="1"><stop offset="0" stop-color="#C9B3EE"/><stop offset=".55" stop-color="#A98BDD"/><stop offset="1" stop-color="#8462BF"/></linearGradient>
<pattern id="c" width="24" height="24" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="12" height="12" fill="#fff" opacity=".055"/><rect x="12" y="12" width="12" height="12" fill="#fff" opacity=".055"/><rect x="12" width="12" height="12" fill="#1b0820" opacity=".05"/><rect y="12" width="12" height="12" fill="#1b0820" opacity=".05"/></pattern></defs>
<rect width="${W}" height="${H}" fill="url(#g)"/><rect width="${W}" height="${H}" fill="url(#c)"/>
<g transform="translate(${X(-8.8)} ${Z(31.1)}) scale(${17.6*cm/70})"><path d="${G}" fill="#2A0F33"/><circle cx="35" cy="35" r="20.4" fill="${ball}" opacity="${op}"/><path d="M26.8 16.3C37.0 25.6 37.0 44.4 26.8 53.7" fill="none" stroke="#2A0F33" stroke-width="1.6"/></g>
<g transform="translate(${X(-6.1)} ${Z(12.75)})"><svg width="${12.2*cm}" height="${12.2*cm*100/509.4}" viewBox="0 0 509.4 100">${word('#FFFFFF','#DDF23F','#2A0F33').replace(/^<svg[^>]*>/,'<g color="#FFFFFF">').replace('</svg>','</g>')}</svg></g></svg>`;
await shot(face('#DFF52E',1),W,H,'art/face.png',false);await shot(face('#F3EFFA',.92),W,H,'art/face-far.png',false);
await shot(`<div style="width:2560px">${word('#F6F2FF','#DDF23F','#2A0F33')}</div>`,2560,503,'art/floor.png');
await shot(`<div style="width:2560px">${word('#FFFFFF','#DDF23F','#190321')}</div>`,2560,503,'art/glass.png');
await b.close()})()
