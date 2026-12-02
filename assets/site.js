/* Interactive parts of the site. Every page reads correctly without this file:
   build.py renders all content, and this script adds the theme switch, the
   Ctrl K menu, the India clock and the domain checker. */
(function(){
"use strict";

const el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n;};
const EMAIL=()=>document.body.dataset.email||"";

/* ------------------------------------------------------------------ motion helpers
   Every effect checks this when it would start. With reduced motion, or in a
   browser too old to say, the page simply shows its final state. */
const calm=()=>typeof matchMedia!=="function"||matchMedia("(prefers-reduced-motion: reduce)").matches;
const CHARSETS=["ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz","0123456789"];
/* A random letter or digit of the same kind as ch; anything else is kept as it is. */
function scrambleChar(ch,rnd=Math.random){
  const s=typeof ch==="string"&&ch.length===1?CHARSETS.find(x=>x.includes(ch)):null;
  return s?s[Math.min(s.length-1,Math.floor(rnd()*s.length))]:ch;
}
/* When each character settles, in ms, spread evenly left to right; null for spaces. */
function settleTimes(text,total=600){
  const cs=[...text],m=cs.filter(c=>!/\s/.test(c)).length;let k=0;
  return cs.map(c=>/\s/.test(c)?null:Math.round(total*++k/m));
}
/* Distance from (x, y) to the farthest corner of a w by h viewport. */
const revealRadius=(x,y,w,h)=>Math.hypot(Math.max(x,w-x),Math.max(y,h-y));
const seqDelay=(i,step=120)=>i*step;

/* ------------------------------------------------------------------ copy to clipboard */
async function copyText(t){
  try{if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(t);return true;}}catch(_){/* fall through */}
  const ta=el("textarea","offscreen");ta.value=t;ta.setAttribute("readonly","");document.body.appendChild(ta);ta.select();
  let ok=false;try{ok=document.execCommand("copy");}catch(_){ok=false;}
  ta.remove();return ok;
}
function wireCopy(btn,getText,state){
  btn.addEventListener("click",async()=>{
    const ok=await copyText(getText());
    state.textContent=ok?"Copied.":"Couldn't copy. Select the text and copy it by hand.";
    clearTimeout(btn._t);btn._t=setTimeout(()=>{state.textContent="";},4000);
  });
}

/* ------------------------------------------------------------------ domain checker
   Each lookup goes to Google and Cloudflare at once over DNS-over-HTTPS. The first
   usable answer wins and the other request is cancelled. A resolver that errors,
   times out or reports SERVFAIL just loses the race; only if both fail does that
   one record show as "No answer", and the rest of the report still renders. */
const CFG={timeoutMs:6000};
const RES=[
  (n,t,sig)=>fetch("https://dns.google/resolve?name="+encodeURIComponent(n)+"&type="+t,{signal:sig,referrerPolicy:"no-referrer",credentials:"omit"}),
  (n,t,sig)=>fetch("https://cloudflare-dns.com/dns-query?name="+encodeURIComponent(n)+"&type="+t,{headers:{accept:"application/dns-json"},signal:sig,referrerPolicy:"no-referrer",credentials:"omit"})
];
const TN={TXT:16,MX:15,CNAME:5};
const RCODE={1:"FORMERR",2:"SERVFAIL",4:"NOTIMP",5:"REFUSED"};
class DnsError extends Error{constructor(kind,code){super(kind+(code!=null?" "+code:""));this.kind=kind;this.code=code;}}
/* Promise.any, for browsers that lack it */
function firstOf(ps){return new Promise((res,rej)=>{let left=ps.length;const errs=[];if(!left)rej(errs);
  ps.forEach((p,i)=>Promise.resolve(p).then(res,e=>{errs[i]=e;if(--left===0)rej(errs);}));});}
function q(name,type){
  const ctl=RES.map(()=>new AbortController());
  const tries=RES.map((r,i)=>Promise.resolve().then(()=>r(name,type,ctl[i].signal)).then(async res=>{
    if(!res.ok)throw new DnsError("http",res.status);
    let j;try{j=await res.json();}catch(_){throw new DnsError("bad");}
    if(!j||typeof j.Status!=="number")throw new DnsError("bad");
    if(j.Status!==0&&j.Status!==3)throw new DnsError("rcode",j.Status);
    return{status:j.Status,answers:(Array.isArray(j.Answer)?j.Answer:[]).filter(a=>a&&a.type===TN[type]).map(a=>String(a.data))};
  }));
  let timer;
  const limit=new Promise((_,rej)=>{timer=setTimeout(()=>rej([new DnsError("timeout")]),CFG.timeoutMs);});
  return Promise.race([firstOf(tries),limit])
    .catch(errs=>{const list=(Array.isArray(errs)?errs:[errs]).filter(Boolean);
      throw list.find(e=>e.kind==="rcode")||list.find(e=>e.kind==="timeout")||new DnsError("network");})
    .finally(()=>{clearTimeout(timer);ctl.forEach(c=>c.abort());});
}

/* Two-label public suffixes common in the markets this checker is for. Used only to
   find the organisational domain whose DMARC policy a subdomain inherits. */
const SUFFIX2=new Set(("co.in net.in org.in firm.in gen.in ind.in ac.in edu.in res.in gov.in nic.in mil.in "+
  "co.uk org.uk me.uk ltd.uk plc.uk net.uk ac.uk gov.uk nhs.uk com.au net.au org.au edu.au gov.au "+
  "co.nz net.nz org.nz com.sg edu.sg gov.sg com.my com.hk com.cn com.tw co.jp ne.jp or.jp ac.jp co.kr "+
  "co.za com.br com.mx com.ar com.tr com.sa com.pk com.bd com.np com.lk co.id co.th com.ph com.vn com.ng co.ke").split(" "));
function orgDomain(d){const p=d.split(".");const two=p.slice(-2).join(".");return p.slice(SUFFIX2.has(two)&&p.length>2?-3:-2).join(".");}

function normalizeDomain(v){
  let d=String(v==null?"":v).trim();
  if(!d||d.length>300||/\s/.test(d))return null;
  if(d.includes("@"))d=d.slice(d.lastIndexOf("@")+1);
  d=d.replace(/^[a-z][a-z0-9+.-]*:\/\//i,"").split(/[/?#]/)[0].replace(/:\d*$/,"").replace(/\.+$/,"");
  if(!d||d.includes("[")||d.includes(":"))return null;
  let host;try{host=new URL("http://"+d).hostname;}catch(_){return null;} /* lowercases, and turns IDNs into punycode */
  if(/^[\d.]+$/.test(host))return null; /* an IP address, not a domain */
  if(host.startsWith("www.")&&host.indexOf(".",4)>0)host=host.slice(4);
  if(SUFFIX2.has(host))return null;
  const label="[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?";
  return new RegExp("^(?=.{4,253}$)(?:"+label+"\\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})$").test(host)?host:null;
}
/* The name as the visitor typed it, for display when lookups used the punycode form */
function unicodeName(v){const h=String(v).trim().toLowerCase().split("@").pop().replace(/^[a-z][a-z0-9+.-]*:\/\//,"").split(/[/?#:]/)[0].replace(/\.+$/,"");
  return h.startsWith("www.")&&h.indexOf(".",4)>0?h.slice(4):h;}
function cleanTxt(s){s=String(s).trim();if(s.startsWith('"'))s=s.replace(/"\s+"/g,"").replace(/^"|"$/g,"");return s;}
function provider(mx){const h=mx.join(" ").toLowerCase();if(/google\.com|googlemail\.com/.test(h))return"Google Workspace";if(/protection\.outlook\.com/.test(h))return"Microsoft 365";if(/zoho\./.test(h))return"Zoho Mail";return null;}
const tag=(rec,k)=>((rec.match(new RegExp("(?:^|;)\\s*"+k+"\\s*=\\s*([a-z]+)","i"))||[])[1]||"").toLowerCase();

async function lookup(d){
  const org=orgDomain(d),jobs={txt:q(d,"TXT"),mx:q(d,"MX"),dmarc:q("_dmarc."+d,"TXT"),
    gk:q("google._domainkey."+d,"TXT"),mk:q("selector1._domainkey."+d,"CNAME")};
  if(org!==d)jobs.orgDmarc=q("_dmarc."+org,"TXT");
  const keys=Object.keys(jobs),settled=await Promise.allSettled(keys.map(k=>jobs[k]));
  const r={domain:d,org};
  keys.forEach((k,i)=>{r[k]=settled[i].status==="fulfilled"?settled[i].value:{error:settled[i].reason};});
  return r;
}

/* Turns raw answers into checks. A record whose lookup failed is reported as
   "No answer", never as missing, so an outage can't produce a false finding. */
function analyze(r){
  const out={checks:[],bad:0,soft:0,unknown:0};
  const add=(what,state,text,rec)=>{out.checks.push({what,state,text,rec});if(state==="fail")out.bad++;else if(state==="warn")out.soft++;else if(state==="unknown")out.unknown++;};
  const ok=x=>x&&!x.error;
  const NOANS="Neither DNS service gave an answer for this record. Try again in a minute.";
  let mail=null,mx=[];
  if(ok(r.mx)){
    mx=r.mx.answers.map(x=>x.trim());
    const nullMx=mx.length===1&&/^0\s+\.$/.test(mx[0]);mail=mx.length>0&&!nullMx;
    if(mail){const p=provider(mx);add("Mail","info","This domain receives email"+(p?" through "+p+".":"."),mx.join("\n"));}
    else if(nullMx)add("Mail","info","This domain says it accepts no email (a null MX record). It should still tell providers to reject anything sent in its name.");
    else add("Mail","info","No mail servers are listed, so this domain probably doesn't receive email. It should still tell providers to reject anything sent in its name.");
  }else add("Mail","unknown",NOANS);

  if(!ok(r.txt))add("SPF","unknown",NOANS);
  else{const spf=r.txt.answers.map(cleanTxt).filter(t=>/^v=spf1(\s|$)/i.test(t));
    if(!spf.length)add("SPF","fail",mail===false?"No SPF record. Publishing v=spf1 -all says this domain sends no email.":"No SPF record, so providers have no list of servers allowed to send as this domain.");
    else if(spf.length>1)add("SPF","fail","Two or more SPF records. That is an error, so SPF fails for every message until they are merged.",spf.join("\n"));
    else{const s=spf[0],all=(s.match(/\s([+?~-]?)all(?=\s|$)/i)||[])[1];
      if(all==="+"||all==="")add("SPF","fail","The record lets any server in the world send as this domain.",s);
      else if(all==="?")add("SPF","warn","The record ends in ?all, which says nothing about unlisted servers.",s);
      else if(all===undefined&&!/(^|\s)redirect=/i.test(s))add("SPF","warn","The record has no closing all rule, so unlisted servers aren't flagged.",s);
      else add("SPF","pass","One SPF record, correctly formed.",s);}}

  const dm=ok(r.dmarc)?r.dmarc.answers.map(cleanTxt).filter(t=>/^v=dmarc1(\s*;|\s*$)/i.test(t)):null;
  if(!dm)add("DMARC","unknown",NOANS);
  else if(dm.length>1)add("DMARC","fail","More than one DMARC record, which providers treat as none.",dm.join("\n"));
  else if(dm.length===1){const p=tag(dm[0],"p");
    if(p==="reject"||p==="quarantine")add("DMARC","pass","Enforced with p="+p+". Forged mail should be "+(p==="reject"?"refused.":"sent to spam."),dm[0]);
    else add("DMARC","warn","Monitoring only (p="+(p||"none")+"). A sensible first step, but forged mail is still delivered.",dm[0]);}
  else if(r.org===r.domain)add("DMARC","fail","No DMARC policy, so nothing tells providers to reject email that falsely claims to be from this domain.");
  else if(!ok(r.orgDmarc))add("DMARC","unknown","No record of its own, and the parent domain "+r.org+" couldn't be checked. Try again in a minute.");
  else{const odm=r.orgDmarc.answers.map(cleanTxt).filter(t=>/^v=dmarc1(\s*;|\s*$)/i.test(t));
    if(odm.length!==1)add("DMARC","fail","No DMARC policy here or on "+r.org+", so nothing tells providers to reject forged mail.",odm.join("\n")||undefined);
    else{const p=tag(odm[0],"sp")||tag(odm[0],"p"),via=tag(odm[0],"sp")?"sp=":"p=";
      if(p==="reject"||p==="quarantine")add("DMARC","pass","No record of its own, but it inherits "+r.org+"'s policy, "+via+p+".",odm[0]);
      else add("DMARC","warn","No record of its own. It inherits "+r.org+"'s policy, "+via+(p||"none")+", which only monitors.",odm[0]);}}

  const prov=mail?provider(mx):null;
  if(prov==="Google Workspace"||prov==="Microsoft 365"){
    const g=prov==="Google Workspace",res=g?r.gk:r.mk;
    if(!ok(res))add("DKIM","unknown",NOANS);
    else if(g?res.answers.some(a=>/v=dkim1|(^|;)\s*p=/i.test(cleanTxt(a))):res.answers.length>0)add("DKIM","pass","A DKIM key is published for "+prov+".");
    else add("DKIM","warn","No key at "+prov+"'s default selector, so signing with your own domain is probably off. A custom selector wouldn't show here.");
  }else if(mail)add("DKIM","info","Not checked. It needs your provider's selector, which isn't public.");

  const n=out.bad;
  out.verdict=n?(n===1?"One problem to fix.":n+" problems to fix."):out.soft?"Set up, with room to tighten.":out.unknown?"Nothing wrong found so far, but some checks got no answer.":"Well protected.";
  if(out.unknown&&(n||out.soft))out.verdict+=" Some checks got no answer.";
  out.help=n>0||out.soft>0;
  return out;
}

/* ------------------------------------------------------------------ enquiry email
   The enquiry email with the subject and a short form already filled in: a mailto link for the
   [data-enquiry] buttons and the checker result, and Gmail and Outlook compose links
   ([data-enquiry-web]) under each for people with no mail app, for whom mailto does nothing.
   build.py bakes the buttons' generic versions in, so they work without JavaScript; once the checker
   knows the domain, the result is built with it and every enquiry link on the page is rewritten.
   enquiry.py builds the same strings in Python; a test checks they agree exactly. */
const ENQUIRY_LINES=["Domain:","Email provider (Google Workspace, Microsoft 365, Zoho, other, not sure):",
  "Services that send email for us (invoicing, newsletters, online store, other):","Best time for a call:"];
const MAILTO_MAX=1900; /* stays well inside what mail clients and browsers accept */
const enc=encodeURIComponent;
function enquiryText(d){const lines=ENQUIRY_LINES.slice();if(d)lines[0]="Domain: "+d;
  return{subject:d?"Email security for "+d:"Email security for my business",body:lines.join("\r\n")};}
const mailtoOf=(email,t)=>"mailto:"+email+"?subject="+enc(t.subject)+"&body="+enc(t.body);
/* A domain so long that the mailto link would pass MAILTO_MAX is left out, so all three links
   always carry the same subject and body. */
function enquiryParts(email,domain){
  const d=domain==null?"":String(domain).trim();
  const t=enquiryText(d);
  return mailtoOf(email,t).length<MAILTO_MAX?t:enquiryText("");
}
function enquiryMailto(email,domain){return mailtoOf(email,enquiryParts(email,domain));}
function enquiryGmail(email,domain){const t=enquiryParts(email,domain);
  return"https://mail.google.com/mail/?view=cm&fs=1&to="+enc(email)+"&su="+enc(t.subject)+"&body="+enc(t.body);}
function enquiryOutlook(email,domain){const t=enquiryParts(email,domain);
  return"https://outlook.live.com/mail/0/deeplink/compose?to="+enc(email)+"&subject="+enc(t.subject)+"&body="+enc(t.body);}
const WEB_MAIL={gmail:enquiryGmail,outlook:enquiryOutlook};
function setEnquiryLinks(domain){
  document.querySelectorAll("a[data-enquiry]").forEach(a=>{a.href=enquiryMailto(EMAIL(),domain);});
  document.querySelectorAll("a[data-enquiry-web]").forEach(a=>{const f=WEB_MAIL[a.dataset.enquiryWeb];if(f)a.href=f(EMAIL(),domain);});
}

const LBL={pass:"OK",warn:"Weak",fail:"Problem",info:"Info",unknown:"No answer"};
/* The checker result's mailto link and the web-mail line under it, built from the same functions as the
   price box links and marked the same way, so setEnquiryLinks keeps all of them on the checked domain. */
function mailLink(email,domain){const a=el("a",null,email);a.href=enquiryMailto(email,domain);a.dataset.enquiry="";return a;}
function webmailLine(email,domain){
  const p=el("p","webmail");
  const link=(kind,label)=>{const a=el("a",null,label);a.href=WEB_MAIL[kind](email,domain);a.dataset.enquiryWeb=kind;
    a.target="_blank";a.rel="noopener noreferrer";a.append(el("span","offscreen"," (opens in a new tab)"));return a;};
  const b=el("button","linkbtn","copy address");b.type="button";b.dataset.copy=email;
  const st=el("span","copied mono");st.setAttribute("role","status");
  wireCopy(b,()=>b.dataset.copy,st);
  p.append("No mail app? Open in ",link("gmail","Gmail")," · ",link("outlook","Outlook")," · ",b," ",st);
  return p;
}
/* What to do next, under the checks: write for help (with the web-mail line), or nothing urgent. */
function nextSteps(d,a,email){
  const nx=el("p","next");
  if(a.help){nx.append("Want it fixed? Write to ",mailLink(email,d)," and I'll send a free summary. The email opens with your domain filled in.");
    return[nx,webmailLine(email,d)];}
  nx.textContent=a.unknown?"Run the check again in a minute to fill in the gaps."
    :"Nothing urgent. When you add a new email tool, add it to SPF and turn on its DKIM signing.";
  return[nx];
}
/* The full result is in the DOM and the verdict has focus before any row fades in. */
let reveal=[];
function cancelReveal(){reveal.forEach(a=>a.cancel());reveal=[];}
function show(box,nodes,isErr){
  cancelReveal();
  box.className="result"+(isErr?" err":"");box.replaceChildren(...nodes);box.hidden=false;
  const first=box.firstChild;first.tabIndex=-1;first.focus({preventScroll:false});
  if(!calm()&&typeof first.animate==="function")reveal=nodes.map((n,i)=>n.animate(
    [{opacity:0,transform:"translateY(4px)"},{opacity:1,transform:"none"}],{duration:240,delay:seqDelay(i),easing:"ease-out",fill:"backwards"}));
}
function render(box,d,a){
  const nodes=[el("p","v",d+": "+a.verdict)];
  a.checks.forEach(c=>{const r=el("div","chk");r.append(el("div","what",c.what),el("div","st "+c.state,LBL[c.state]));
    const b=el("div");b.append(el("p",null,c.text));if(c.rec)b.append(el("div","rec",c.rec));r.append(b);nodes.push(r);});
  nodes.push(...nextSteps(d,a,EMAIL()));show(box,nodes,false);
}
function failMsg(err,d){
  if(typeof navigator!=="undefined"&&navigator.onLine===false)return"You're offline. Connect to the internet and try again.";
  if(err&&err.kind==="rcode")return"The DNS servers for "+d+" answered with an error ("+(RCODE[err.code]||"code "+err.code)+"), so its records can't be read. Mail servers can't read them either, which is worth fixing on its own.";
  if(err&&err.kind==="timeout")return"Neither Google's nor Cloudflare's DNS service answered within "+CFG.timeoutMs/1000+" seconds. Try again in a minute.";
  return"Couldn't reach Google's or Cloudflare's DNS service. Check your connection, or allow dns.google and cloudflare-dns.com if a blocker or office network stops them, then try again.";
}
/* Decides what to show for a finished lookup: a report, or one clear error. */
function outcome(r){
  const core=[r.txt,r.mx,r.dmarc];
  if(core.every(x=>x.error)){const errs=core.map(x=>x.error);return{error:errs.find(e=>e.kind==="rcode")||errs.find(e=>e.kind==="timeout")||errs[0]};}
  if(!r.txt.error&&!r.mx.error&&r.txt.status===3&&r.mx.status===3)return{missing:true};
  return{report:analyze(r)};
}
function wireChecker(){
  const f=document.getElementById("checker");if(!f)return;
  const inp=document.getElementById("domain"),btn=document.getElementById("go"),box=document.getElementById("result");
  let seq=0;
  f.hidden=false;
  f.addEventListener("submit",async e=>{
    e.preventDefault();cancelReveal();
    const d=normalizeDomain(inp.value);
    if(!d){const m=el("p",null,"Enter a domain like yourbusiness.com, or a full email address.");m.setAttribute("role","alert");show(box,[m],true);inp.focus();return;}
    if(navigator.onLine===false){show(box,[el("p",null,failMsg(null,d))],true);return;}
    const my=++seq;
    btn.disabled=true;btn.textContent="Checking";box.setAttribute("aria-busy","true");
    try{
      const o=outcome(await lookup(d));
      if(my!==seq)return; /* a newer check has started; drop this one */
      if(o.error)show(box,[el("p",null,failMsg(o.error,d))],true);
      else if(o.missing)show(box,[el("p",null,d+" doesn't exist in DNS. Check the spelling.")],true);
      else{const shown=d.includes("xn--")?unicodeName(inp.value)||d:d;render(box,shown,o.report);setEnquiryLinks(shown);}
    }catch(err){if(my===seq)show(box,[el("p",null,failMsg(err,d))],true);}
    finally{if(my===seq){btn.disabled=false;btn.textContent="Check";box.removeAttribute("aria-busy");}}
  });
}

/* ------------------------------------------------------------------ theme
   The saved choice is applied before first paint by the small inline script in
   <head>. Here we only wire the switch. */
function currentTheme(){
  const t=document.documentElement.dataset.theme;if(t)return t;
  return window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";
}
function labelTheme(){const b=document.getElementById("theme");if(b)b.setAttribute("aria-label",currentTheme()==="dark"?"Switch to light theme":"Switch to dark theme");}
function applyTheme(){
  const t=currentTheme()==="dark"?"light":"dark";
  document.documentElement.dataset.theme=t;
  try{localStorage.setItem("theme",t);}catch(_){/* private mode: the choice lasts for this page only */}
  labelTheme();syncCal();
}
/* The Cal.com calendar on contact.html follows the visitor's system theme by itself. Only when the
   visitor's own choice differs from it does the frame get theme=, which reloads it in that theme. */
function calSrc(src,theme){
  const u=new URL(src);if(theme)u.searchParams.set("theme",theme);else u.searchParams.delete("theme");return u.toString();
}
function syncCal(){
  const f=document.querySelector("iframe[data-cal]");if(!f)return;
  const chosen=document.documentElement.dataset.theme,system=window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";
  const next=calSrc(f.src,chosen&&chosen!==system?chosen:null);
  if(next!==f.src)f.src=next;
}
/* The new theme spreads as a circle from the switch. Without the View Transitions
   API, with reduced motion, or in a hidden tab, it changes at once. */
let vt=null;
function toggleTheme(){
  const doc=document;
  if(typeof doc.startViewTransition!=="function"||calm()||doc.hidden){applyTheme();return;}
  if(vt)vt.skipTransition(); /* finish the running one first, so fast clicks never flicker */
  const b=doc.getElementById("theme"),r=b&&b.getBoundingClientRect(),w=innerWidth,h=innerHeight;
  const x=r&&r.width?r.left+r.width/2:w/2,y=r&&r.height?r.top+r.height/2:h/2;
  const t=vt=doc.startViewTransition(applyTheme);
  t.ready.then(()=>{doc.documentElement.animate({clipPath:["circle(0px at "+x+"px "+y+"px)","circle("+revealRadius(x,y,w,h)+"px at "+x+"px "+y+"px)"]},
    {duration:400,easing:"ease-out",pseudoElement:"::view-transition-new(root)"});},()=>{});
  t.finished.then(()=>{if(vt===t)vt=null;},()=>{if(vt===t)vt=null;});
}
function wireTheme(){
  const b=document.getElementById("theme");if(!b)return;
  b.hidden=false;labelTheme();b.addEventListener("click",toggleTheme);
  if(window.matchMedia){const mq=matchMedia("(prefers-color-scheme: dark)");if(mq.addEventListener)mq.addEventListener("change",labelTheme);}
}

/* ------------------------------------------------------------------ clock */
const IST_OFFSET=330; /* minutes east of UTC */
function relToIST(visitorOffset){
  const d=IST_OFFSET-visitorOffset;if(d===0)return"same time as you";
  const a=Math.abs(d),h=Math.floor(a/60),m=a%60;
  return(h?h+"h":"")+(h&&m?" ":"")+(m?m+"m":"")+(d>0?" ahead of you":" behind you");
}
function wireClock(){
  const w=document.getElementById("clock");if(!w)return;
  let fmt;try{fmt=new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"});}catch(_){return;}
  const t=document.getElementById("clock-time"),tick=()=>{t.textContent=fmt.format(new Date());};
  tick();document.getElementById("clock-rel").textContent=relToIST(-new Date().getTimezoneOffset());
  w.hidden=false;setInterval(tick,1000);
}

/* ------------------------------------------------------------------ Ctrl K menu */
function matches(text,query){
  const words=String(query).trim().toLowerCase().split(/\s+/).filter(Boolean);
  return words.every(w=>text.includes(w));
}
function wireCmdk(){
  const dlg=document.getElementById("cmdk"),opener=document.getElementById("cmdk-open");
  if(!dlg||typeof dlg.showModal!=="function")return; /* very old browsers keep the normal navigation */
  const input=document.getElementById("cmdk-q"),list=document.getElementById("cmdk-list"),empty=document.getElementById("cmdk-empty");
  const items=[...list.querySelectorAll("a,button")].map((e,i)=>{
    e.id="cmdk-i"+i;e.setAttribute("role","option");e.tabIndex=-1;e.parentNode.setAttribute("role","none");
    return{e,li:e.parentNode,label:e.textContent,text:(e.textContent+" "+(e.dataset.k||"")).toLowerCase()};
  });
  let vis=items,sel=0;
  const keyLabel=/Mac|iPhone|iPad/.test(navigator.platform||navigator.userAgent)?"⌘ K":"Ctrl K";
  function paint(){
    items.forEach(it=>it.e.setAttribute("aria-selected","false"));
    if(vis[sel]){vis[sel].e.setAttribute("aria-selected","true");input.setAttribute("aria-activedescendant",vis[sel].e.id);vis[sel].e.scrollIntoView({block:"nearest"});}
    else input.removeAttribute("aria-activedescendant");
  }
  function filter(){vis=items.filter(it=>{const ok=matches(it.text,input.value);it.li.hidden=!ok;return ok;});sel=0;empty.hidden=vis.length>0;paint();}
  function show(){input.value="";filter();dlg.showModal();input.focus();}
  function run(it){
    if(!it)return;const a=it.e.dataset.action;
    if(a==="theme"){toggleTheme();dlg.close();}
    else if(a==="copy-email"){copyText(EMAIL()).then(ok=>{
      if(!ok){it.e.textContent="Couldn't copy. The address is "+EMAIL();setTimeout(()=>{it.e.textContent=it.label;},5000);return;}
      dlg.close();
      if(opener){opener.textContent="copied";setTimeout(()=>{opener.textContent=keyLabel;},1500);}
    });}
    else{dlg.close();it.e.click();}
  }
  input.addEventListener("input",filter);
  input.addEventListener("keydown",e=>{
    if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();if(vis.length){sel=(sel+(e.key==="ArrowDown"?1:vis.length-1))%vis.length;paint();}}
    else if(e.key==="Enter"){e.preventDefault();run(vis[sel]);}
  });
  list.addEventListener("click",e=>{const t=e.target.closest("button");if(!t)return;e.preventDefault();run(items.find(x=>x.e===t));});
  list.addEventListener("mousemove",e=>{const t=e.target.closest("a,button"),i=vis.findIndex(x=>x.e===t);if(i>=0&&i!==sel){sel=i;paint();}});
  dlg.addEventListener("click",e=>{if(e.target===dlg)dlg.close();}); /* a click on the backdrop */
  document.addEventListener("keydown",e=>{
    if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&e.key.toLowerCase()==="k"){e.preventDefault();if(dlg.open)dlg.close();else show();}
  });
  if(opener){
    opener.textContent=keyLabel;
    opener.hidden=false;opener.addEventListener("click",show);
  }
}

function wireCopyButtons(){
  document.querySelectorAll("[data-copy]").forEach(b=>{
    const line=b.closest("[hidden]");if(line)line.hidden=false;
    wireCopy(b,()=>b.dataset.copy,b.parentNode.querySelector(".copied"));
  });
}

/* ------------------------------------------------------------------ decrypting name
   The home page h1 resolves from random characters, left to right. Each letter is a
   span holding the real letter (transparent, so it keeps the exact width and line
   breaks) with the scrambled one drawn over it. Screen readers get aria-label, and
   at the end the original text node is put back. */
let dcStop=null;
function wireDecrypt(){
  if(dcStop)dcStop();
  const h=document.querySelector(".intro h1");
  if(!h||calm()||typeof requestAnimationFrame!=="function")return;
  const text=h.textContent,times=settleTimes(text),spans=[],frag=document.createDocumentFragment();
  [...text].forEach((c,i)=>{
    if(times[i]==null){frag.append(c);return;}
    const s=el("span","dc",c);s.setAttribute("aria-hidden","true");s.dataset.s=scrambleChar(c);
    spans.push([s,c,times[i]]);frag.append(s);
  });
  h.setAttribute("aria-label",text);h.replaceChildren(frag);
  document.documentElement.classList.remove("dc-wait");
  let raf=0,t0=null,last=0;
  const stop=()=>{cancelAnimationFrame(raf);h.textContent=text;h.removeAttribute("aria-label");removeEventListener("pagehide",stop);dcStop=null;};
  const tick=now=>{
    if(t0===null)t0=now;
    const t=now-t0,swap=t-last>=40;if(swap)last=t;
    let left=0;
    for(const [s,c,at] of spans){if(t>=at)s.dataset.s=c;else{left++;if(swap)s.dataset.s=scrambleChar(c);}}
    if(left)raf=requestAnimationFrame(tick);else stop();
  };
  raf=requestAnimationFrame(tick);addEventListener("pagehide",stop);dcStop=stop;
}

/* ------------------------------------------------------------------ dashboard chart
   The line draws in the first time the chart is half visible, then the points fade
   in. The animations are paused from the start, so the line never shows and then
   vanishes, and they leave no fill behind: the static SVG is the final state. */
/* The length of a polyline from its points. Unlike getTotalLength(), it needs no layout, so it
   works for the layout that CSS is hiding (the chart has a wide and a tall copy). */
function polylineLength(pts){let L=0;for(let i=1;i<pts.length;i++)L+=Math.hypot(pts[i].x-pts[i-1].x,pts[i].y-pts[i-1].y);return L;}
function wireDraw(){
  if(calm()||typeof IntersectionObserver!=="function")return;
  /* Each layout draws in on its own the first time it is half visible, so the hidden one still
     draws in if a rotation or resize later shows it. */
  document.querySelectorAll("svg.chart polyline.series").forEach(line=>{
    if(typeof line.animate!=="function"||!line.points)return;
    const svg=line.ownerSVGElement,L=polylineLength(line.points)+"px";
    const anims=[line.animate([{strokeDasharray:L,strokeDashoffset:L},{strokeDasharray:L,strokeDashoffset:"0px"}],{duration:900,easing:"ease-in-out",fill:"backwards"})];
    svg.querySelectorAll(".pt").forEach(p=>anims.push(p.animate([{opacity:0},{opacity:1}],{duration:200,delay:900,fill:"backwards"})));
    anims.forEach(a=>a.pause());
    const io=new IntersectionObserver(es=>{
      if(es.some(e=>e.isIntersecting&&e.intersectionRatio>=.5)){io.disconnect();anims.forEach(a=>a.play());}
    },{threshold:.5});
    io.observe(svg);
  });
}

/* ------------------------------------------------------------------ glow
   A soft highlight on the page background follows a mouse. Only its transform changes,
   at most once a frame, so nothing on the page is restyled or laid out again. It fades
   out when the pointer leaves the window. site.css keeps it under all content. */
function wireGlow(){
  if(calm()||!matchMedia("(hover: hover) and (pointer: fine)").matches)return;
  const g=el("div","glow"),disc=el("div");g.setAttribute("aria-hidden","true");g.append(disc);document.body.appendChild(g);
  let raf=0,x=0,y=0;
  const move=()=>{raf=0;disc.style.transform="translate("+x+"px,"+y+"px)";g.classList.add("on");};
  addEventListener("pointermove",e=>{if(e.pointerType==="touch")return;x=e.clientX;y=e.clientY;if(!raf)raf=requestAnimationFrame(move);},{passive:true});
  const off=()=>{cancelAnimationFrame(raf);raf=0;g.classList.remove("on");};
  document.addEventListener("mouseout",e=>{if(!e.relatedTarget)off();});
  addEventListener("blur",off);
}

if(typeof document!=="undefined"){
  const run=()=>{for(const fn of [wireDecrypt,syncCal,wireTheme,wireCmdk,wireClock,wireChecker,wireCopyButtons,wireDraw,wireGlow]){
    try{fn();}catch(e){console.error(e);} /* one broken widget must not take the others down */
  }document.documentElement.classList.remove("dc-wait");};
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",run);else run();
}
if(typeof module!=="undefined")module.exports={enquiryMailto,enquiryGmail,enquiryOutlook,nextSteps,MAILTO_MAX,q,lookup,analyze,outcome,normalizeDomain,unicodeName,orgDomain,cleanTxt,provider,failMsg,relToIST,matches,CFG,DnsError,scrambleChar,settleTimes,revealRadius,seqDelay,polylineLength,calSrc};
})();
