// ACR DAILY: the Twitch alerts layer, over every scene of a stream (the user, 2 Dec 2026: "stream overlays ... which
// react to all the bits, subs etc. ... nice effects? ... i'm shutting off streamlabs"): in place of Streamlabs' alert box.
//
//   /broadcast/alerts   a 1920 x 1080 browser source, transparent: each alert (src/twitchsubs.js, /api/broadcast/twitch)
//                       in turn, with its own effect and sound, made here (WebAudio: no sound files to fetch):
//     follow   a small card top right, a chime                                          4 s
//     sub      the banner, confetti, a fanfare (Tier 2/3: more of it)                   7 s
//     resub    the banner, the months counted up, confetti, the fanfare                 7 s
//     gift     the banner, gifts in the confetti, the count; 10+ a GIFT BOMB: the edges glow     7-10 s
//     cheer    the banner, the Bits counted up, gems falling in Twitch's Bits colours, coins; the more Bits, the more
//              gems and the longer                                                       6-11 s
//     raid     a full-width RAID band, speed lines across the screen, a horn            9 s
//     sound    a small card bottom left while a viewer's Channel Points sound plays (the sound itself: the sound board
//              on the streamer's PC, D:\ACR-Stream\soundboard)                           while it plays
//
// Options: sfx=0 (no sounds of its own), vol=0-100 (theirs, 70), follows=0 (none shown), sounds=0 (no sound cards),
// sy=<px> (the sound card's distance from the foot, 200; the dailies layout: 330, inside the game's picture),
// demo=1 (each kind once, then every 20 s: to place the source; never on a stream).
// The first look starts from the newest alert: nothing old is shown when the source loads.
import { N_, langTag, t } from './i18n.js';

const WORDS = [N_('NEW FOLLOWER'), N_('NEW SUB'), N_('RESUB'), N_('GIFT SUBS'), N_('GIFT BOMB'), N_('BITS'), N_('RAID'), N_('SOUND'),
  N_('Thank you!'), N_('{0} subscribed!'), N_('{0} subscribed at Tier {1}!'), N_('{0} resubscribed: {1} months!'), N_('{0} gifted a sub!'),
  N_('{0} gifted {1} subs!'), N_('{0} cheered {1} Bits!'), N_('{0} is raiding with {1} viewers!'), N_('{0} followed!'),
  N_('just followed'), N_('TIER {0}'), N_('MONTHS'), N_('SUBS'), N_('VIEWERS'), N_('Welcome, raiders!'), N_('{0} played {1}')];

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

/** The page; q: its URLSearchParams. */
export function alertsPage(q) {
  const words = Object.fromEntries(WORDS.map((w) => [w, t(w)]));
  const cfg = { sfx: q.get('sfx') !== '0', vol: Math.max(0, Math.min(100, q.get('vol') == null ? 70 : +q.get('vol') || 0)) / 100,
    follows: q.get('follows') !== '0', sounds: q.get('sounds') !== '0', demo: q.get('demo') === '1',
    sy: Math.max(20, Math.min(1000, +(q.get('sy') || 200) || 200)) };
  return `<!doctype html><html lang="${esc(langTag())}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACR DAILY: Alerts</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800;900&display=swap">
<style>
:root{--tw:#9146FF;--tw2:#BF94FF;--tw3:#772CE8;--navy:#0A1428;--navy2:#13213D;--red:#E30613;--white:#fff;--soft:#C9D1E0}
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;overflow:hidden;font-family:"Barlow Condensed",system-ui,sans-serif;color:var(--white);font-variant-numeric:tabular-nums}
canvas{position:absolute;left:0;top:0;width:1920px;height:1080px;pointer-events:none}
/* the edges' glow (a gift bomb, a big cheer, a raid) */
.glow{position:absolute;inset:0;pointer-events:none;opacity:0;box-shadow:inset 0 0 160px 40px var(--gc,var(--tw));transition:opacity .6s}
.glow.on{opacity:1;animation:gl 1.1s ease-in-out infinite alternate}@keyframes gl{from{opacity:.55}to{opacity:1}}
/* the banner: top centre */
.ban{position:absolute;left:50%;top:70px;display:flex;align-items:stretch;transform:translateX(-50%);filter:drop-shadow(0 18px 40px rgba(0,0,0,.55));pointer-events:none}
.ban .k{position:relative;display:flex;align-items:center;padding:0 34px 0 30px;background:var(--bc,var(--tw));font-size:40px;font-weight:900;letter-spacing:.14em;
  clip-path:polygon(0 0,100% 0,calc(100% - 28px) 100%,0 100%);margin-right:-28px;z-index:2;white-space:nowrap}
.ban .k:after{content:"";position:absolute;left:0;top:0;bottom:0;width:8px;background:var(--red)}
.ban .b{position:relative;overflow:hidden;min-width:560px;max-width:1240px;padding:16px 46px 14px 58px;background:linear-gradient(100deg,var(--navy2),var(--navy) 70%);
  clip-path:polygon(28px 0,100% 0,calc(100% - 28px) 100%,0 100%);border-bottom:5px solid var(--bc,var(--tw))}
.ban .n{font-size:84px;font-weight:900;line-height:.95;letter-spacing:.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-shadow:0 4px 18px rgba(0,0,0,.4)}
.ban .x{margin-top:4px;font-size:34px;font-weight:700;color:var(--soft);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ban .c{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 40px 0 54px;margin-left:-28px;background:var(--bc,var(--tw));
  clip-path:polygon(28px 0,100% 0,100% 100%,0 100%);min-width:200px}
.ban .c b{font-size:88px;font-weight:900;line-height:.9}.ban .c span{font-size:22px;font-weight:800;letter-spacing:.2em;opacity:.9}
.ban .sh{position:absolute;top:-20%;bottom:-20%;width:160px;left:-200px;background:linear-gradient(100deg,transparent,rgba(255,255,255,.45),transparent);transform:skewX(-20deg)}
.ban.in .sh{animation:sh 1.1s .35s ease-out}@keyframes sh{to{left:110%}}
.ban{opacity:0}
.ban.in{animation:bin .7s cubic-bezier(.2,1.4,.4,1) forwards}
@keyframes bin{0%{opacity:0;transform:translateX(-50%) translateY(-60px) scale(.7)}60%{opacity:1}100%{opacity:1;transform:translateX(-50%) translateY(0) scale(1)}}
.ban.out{animation:bout .45s ease-in forwards}@keyframes bout{from{opacity:1;transform:translateX(-50%)}to{opacity:0;transform:translateX(-50%) translateY(-50px) scale(.92)}}
.ban .k{animation:kin .5s .1s cubic-bezier(.2,1.3,.4,1) both}@keyframes kin{from{transform:translateX(-80px);opacity:0}to{transform:none;opacity:1}}
.ban .n{animation:nin .55s .2s cubic-bezier(.2,1.2,.4,1) both}@keyframes nin{from{transform:translateY(30px);opacity:0;letter-spacing:.2em}to{transform:none;opacity:1}}
.ban .x{animation:nin .55s .35s cubic-bezier(.2,1.2,.4,1) both}
.ban .c{animation:cin .6s .3s cubic-bezier(.2,1.5,.4,1) both}@keyframes cin{from{transform:scale(.3);opacity:0}to{transform:none;opacity:1}}
.ban.pulse .c b{animation:pu .5s ease-out}@keyframes pu{0%{transform:scale(1.35)}100%{transform:none}}
/* the raid's band: full width, low */
.raid{position:absolute;left:0;right:0;top:380px;height:250px;pointer-events:none;opacity:0}
.raid .bd{position:absolute;left:-5%;right:-5%;top:40px;height:170px;background:linear-gradient(90deg,var(--tw3),var(--tw) 40%,var(--tw3));transform:skewY(-3deg);box-shadow:0 20px 60px rgba(0,0,0,.5)}
.raid .bd:before,.raid .bd:after{content:"";position:absolute;left:0;right:0;height:10px;background:repeating-linear-gradient(90deg,#fff 0 40px,var(--red) 40px 80px)}
.raid .bd:before{top:-10px}.raid .bd:after{bottom:-10px}
.raid .t{position:absolute;left:0;right:0;top:52px;text-align:center;font-size:150px;font-weight:900;letter-spacing:.3em;line-height:1;text-shadow:0 8px 30px rgba(0,0,0,.4);transform:skewY(-3deg)}
.raid .s{position:absolute;left:0;right:0;top:206px;text-align:center;font-size:44px;font-weight:800;transform:skewY(-3deg)}
.raid .s span{background:var(--navy);padding:4px 26px}
.raid.in{animation:rin 9s forwards}
@keyframes rin{0%{opacity:0;transform:translateX(-110%)}6%{opacity:1;transform:translateX(3%)}9%{transform:none}90%{opacity:1;transform:none}100%{opacity:0;transform:translateX(110%)}}
.raid .t{animation:rt 1s ease-in-out infinite alternate}@keyframes rt{from{letter-spacing:.3em}to{letter-spacing:.36em}}
/* a follow: small, top right */
.toast{position:absolute;right:60px;top:70px;display:flex;align-items:center;gap:0;height:84px;filter:drop-shadow(0 12px 28px rgba(0,0,0,.5));pointer-events:none}
.toast .i{width:84px;height:84px;display:flex;align-items:center;justify-content:center;background:var(--tw)}
.toast .i svg{width:44px;height:44px}
.toast .m{height:84px;padding:8px 26px 0 22px;background:var(--navy);border-bottom:4px solid var(--tw)}
.toast .m b{display:block;font-size:40px;font-weight:800;line-height:1;max-width:520px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.toast .m span{font-size:22px;font-weight:700;letter-spacing:.14em;color:var(--tw2)}
.toast.in{animation:tin .5s cubic-bezier(.2,1.4,.4,1) both}@keyframes tin{from{transform:translateX(120%)}to{transform:none}}
.toast.out{animation:tout .4s ease-in both}@keyframes tout{to{transform:translateX(130%)}}
/* a viewer's sound: bottom left */
.snd{position:absolute;left:60px;bottom:200px;display:flex;align-items:center;height:72px;filter:drop-shadow(0 12px 28px rgba(0,0,0,.5));pointer-events:none}
.snd .i{width:72px;height:72px;display:flex;align-items:center;justify-content:center;gap:5px;background:var(--tw)}
.snd .i u{display:block;width:7px;height:16px;background:#fff;animation:eq .5s ease-in-out infinite alternate}
.snd .i u:nth-child(2){animation-delay:.15s}.snd .i u:nth-child(3){animation-delay:.3s}.snd .i u:nth-child(4){animation-delay:.08s}
@keyframes eq{from{height:10px}to{height:40px}}
.snd .m{height:72px;display:flex;flex-direction:column;justify-content:center;padding:0 26px 0 20px;background:var(--navy);border-bottom:4px solid var(--tw)}
.snd .m b{font-size:34px;font-weight:800;line-height:1;white-space:nowrap}.snd .m span{font-size:20px;font-weight:700;letter-spacing:.14em;color:var(--tw2)}
.snd.in{animation:sin .45s cubic-bezier(.2,1.4,.4,1) both}@keyframes sin{from{transform:translateX(-130%)}to{transform:none}}
.snd.out{animation:sout .35s ease-in both}@keyframes sout{to{transform:translateX(-130%)}}
</style></head><body><div id="stage"><canvas id="fx" width="1920" height="1080"></canvas><div class="glow" id="glow"></div></div>
<script>
(function(){
var C=${JSON.stringify(cfg).replace(/</g, '\\u003c')},W=${JSON.stringify(words).replace(/</g, '\\u003c')};
function T(w){var v=W[w]||w;for(var i=1;i<arguments.length;i++)v=v.split('{'+(i-1)+'}').join(arguments[i]);return v}
var S=document.getElementById('stage');
function fit(){var k=Math.min(innerWidth/1920,innerHeight/1080);S.style.transform='scale('+k+')';S.style.left=((innerWidth-1920*k)/2)+'px';S.style.top=((innerHeight-1080*k)/2)+'px'}
addEventListener('resize',fit);fit();
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function add(p){for(var i=1;i<arguments.length;i++)if(arguments[i]!=null)p.appendChild(arguments[i]);return p}
function num(n){return Number(n||0).toLocaleString(C.lang||undefined)}
var HEART='<svg viewBox="0 0 24 24"><path fill="#fff" d="M12 20.5l-1.3-1.2C5.6 14.7 2.5 11.9 2.5 8.4A4.9 4.9 0 0 1 7.4 3.5c1.8 0 3.5.8 4.6 2.1a6.1 6.1 0 0 1 4.6-2.1 4.9 4.9 0 0 1 4.9 4.9c0 3.5-3.1 6.3-8.2 10.9z"/></svg>';

// ---- particles (one canvas): confetti, gems, gifts, sparks, speed lines
var cv=document.getElementById('fx'),g=cv.getContext('2d'),P=[],last=0;
var CONF=['#9146FF','#BF94FF','#E30613','#FFFFFF','#FFD60A','#6CF0A0','#3FA9F5'];
function bitsColour(b){return b>=10000?'#F43021':b>=5000?'#3A9BFF':b>=1000?'#1DB2A5':b>=100?'#9C3EE8':'#979797'}
function burst(kind,n,o){o=o||{};for(var i=0;i<n;i++){var p={k:kind,x:o.x!=null?o.x+(Math.random()-.5)*(o.spread||200):Math.random()*1920,y:o.y!=null?o.y:-40-Math.random()*400,
    vx:(Math.random()-.5)*(o.vx||6),vy:o.vy!=null?o.vy*(0.6+Math.random()*.8):1+Math.random()*3,r:Math.random()*6.28,vr:(Math.random()-.5)*.3,
    s:(o.size||1)*(0.7+Math.random()*.8),c:o.colour||CONF[i%CONF.length],life:o.life||6,age:0,delay:(o.stagger||0)*Math.random()};P.push(p)}}
function streaks(n){for(var i=0;i<n;i++)P.push({k:'streak',x:-300-Math.random()*1600,y:60+Math.random()*960,vx:40+Math.random()*40,vy:0,s:1,c:i%3?'rgba(191,148,255,.8)':'rgba(255,255,255,.9)',life:3,age:0,delay:Math.random()*6,len:200+Math.random()*400})}
function gem(x,y,s,c){g.beginPath();g.moveTo(x,y-14*s);g.lineTo(x+11*s,y-2*s);g.lineTo(x,y+16*s);g.lineTo(x-11*s,y-2*s);g.closePath();g.fillStyle=c;g.fill();
  g.beginPath();g.moveTo(x,y-14*s);g.lineTo(x+4*s,y-2*s);g.lineTo(x,y+16*s);g.lineTo(x-4*s,y-2*s);g.closePath();g.fillStyle='rgba(255,255,255,.35)';g.fill()}
function box(x,y,s,c){var w=22*s;g.fillStyle=c;g.fillRect(x-w/2,y-w/2,w,w);g.fillStyle='#fff';g.fillRect(x-w/2,y-2*s,w,4*s);g.fillRect(x-2*s,y-w/2,4*s,w)}
function frame(ts){var dt=last?Math.min(.05,(ts-last)/1000):0;last=ts;g.clearRect(0,0,1920,1080);
  for(var i=P.length-1;i>=0;i--){var p=P[i];if(p.delay>0){p.delay-=dt;continue}p.age+=dt;if(p.age>p.life||p.y>1200||p.x>2400){P.splice(i,1);continue}
    var fade=Math.min(1,(p.life-p.age)/.8);g.globalAlpha=fade;
    if(p.k==='streak'){p.x+=p.vx*dt*60;var gr=g.createLinearGradient(p.x-p.len,0,p.x,0);gr.addColorStop(0,'rgba(255,255,255,0)');gr.addColorStop(1,p.c);g.strokeStyle=gr;g.lineWidth=3;g.beginPath();g.moveTo(p.x-p.len,p.y);g.lineTo(p.x,p.y);g.stroke();continue}
    p.vy+=(p.k==='spark'?.25:.06)*dt*60;p.vx*=.995;p.x+=p.vx*dt*60;p.y+=p.vy*dt*60;p.r+=p.vr*dt*60;
    g.save();g.translate(p.x,p.y);
    if(p.k==='conf'){g.rotate(p.r);g.scale(1,Math.cos(p.r*2));g.fillStyle=p.c;g.fillRect(-7*p.s,-4*p.s,14*p.s,8*p.s)}
    else if(p.k==='gem'){g.rotate(Math.sin(p.r)*.3);g.shadowColor=p.c;g.shadowBlur=14;gem(0,0,p.s,p.c)}
    else if(p.k==='gift'){g.rotate(Math.sin(p.r)*.4);box(0,0,p.s,p.c)}
    else if(p.k==='spark'){g.fillStyle=p.c;g.beginPath();g.arc(0,0,3*p.s,0,6.28);g.fill()}
    g.restore()}
  g.globalAlpha=1;requestAnimationFrame(frame)}
requestAnimationFrame(frame);
function glow(on,c){var e=document.getElementById('glow');if(c)e.style.setProperty('--gc',c);e.className='glow'+(on?' on':'')}

// ---- sounds, made here
var AC=null,M=null;
function ac(){if(!C.sfx)return null;if(!AC){try{AC=new (window.AudioContext||window.webkitAudioContext)();M=AC.createGain();M.gain.value=C.vol;M.connect(AC.destination)}catch(e){return null}}
  if(AC.state==='suspended')AC.resume();return AC}
function tone(f,t0,d,type,v,glide){var a=ac();if(!a)return;var o=a.createOscillator(),e=a.createGain(),t=a.currentTime+t0;o.type=type||'triangle';o.frequency.setValueAtTime(f,t);
  if(glide)o.frequency.exponentialRampToValueAtTime(glide,t+d);e.gain.setValueAtTime(0,t);e.gain.linearRampToValueAtTime(v||.2,t+.015);e.gain.exponentialRampToValueAtTime(.0008,t+d);
  o.connect(e);e.connect(M);o.start(t);o.stop(t+d+.05)}
function noise(t0,d,f0,f1,v){var a=ac();if(!a)return;var n=Math.floor(a.sampleRate*d),b=a.createBuffer(1,n,a.sampleRate),x=b.getChannelData(0);for(var i=0;i<n;i++)x[i]=Math.random()*2-1;
  var s=a.createBufferSource(),bp=a.createBiquadFilter(),e=a.createGain(),t=a.currentTime+t0;s.buffer=b;bp.type='bandpass';bp.Q.value=1.2;bp.frequency.setValueAtTime(f0,t);bp.frequency.exponentialRampToValueAtTime(f1,t+d);
  e.gain.setValueAtTime(0,t);e.gain.linearRampToValueAtTime(v||.3,t+d*.4);e.gain.exponentialRampToValueAtTime(.001,t+d);s.connect(bp);bp.connect(e);e.connect(M);s.start(t)}
var NOTE=function(n){return 440*Math.pow(2,(n-69)/12)};
var SFX={
  follow:function(){tone(NOTE(84),0,.5,'sine',.18);tone(NOTE(91),.09,.7,'sine',.15)},
  sub:function(tier){var r=[72,76,79,84];r.forEach(function(n,i){tone(NOTE(n),i*.1,.35,'square',.07);tone(NOTE(n),i*.1,.4,'triangle',.12)});
    [72,76,79,84].forEach(function(n){tone(NOTE(n+(tier>1?2:0)),.45,1.3,'sawtooth',.045);tone(NOTE(n),.45,1.4,'triangle',.1)});if(tier>=3)[96,91,88].forEach(function(n,i){tone(NOTE(n),.8+i*.12,.6,'sine',.1)})},
  gift:function(n){var k=Math.min(12,3+Math.floor(Math.log2(n+1)*2));for(var i=0;i<k;i++)tone(NOTE(79+(i*5)%24),i*.08,.4,'sine',.12);SFX.sub(1)},
  cheer:function(b){var k=Math.min(40,6+Math.floor(Math.log10(b+1)*7));for(var i=0;i<k;i++){var t0=i*.06+Math.random()*.04;tone(2200+Math.random()*1800,t0,.12,'square',.03);tone(3200+Math.random()*1400,t0+.03,.18,'sine',.07)}
    tone(NOTE(84),k*.06+.05,.9,'triangle',.15);tone(NOTE(88),k*.06+.12,.9,'triangle',.12);tone(NOTE(91),k*.06+.2,1.1,'triangle',.12)},
  raid:function(){noise(0,1.4,300,3000,.35);[0,.7,1.4].forEach(function(t0){tone(NOTE(55),t0+.2,.6,'sawtooth',.09,NOTE(60));tone(NOTE(62),t0+.2,.6,'sawtooth',.07,NOTE(67))});
    [60,64,67,72].forEach(function(n){tone(NOTE(n),2.3,1.6,'sawtooth',.05);tone(NOTE(n),2.3,1.6,'triangle',.09)})},
  whoosh:function(){noise(0,.5,800,3500,.18)}};
function sfx(k,a){try{if(SFX[k])SFX[k](a)}catch(e){}}

// ---- the alerts, one after another
function count(e,to,ms){var t0=performance.now();(function st(){var k=Math.min(1,(performance.now()-t0)/ms);k=1-Math.pow(1-k,3);e.textContent=num(Math.round(to*k));if(k<1)requestAnimationFrame(st)})()}
function banner(label,name,text,big,bigLabel,colour,ms,onIn){var b=el('div','ban');if(colour)b.style.setProperty('--bc',colour);
  add(b,el('div','k',label),add(el('div','b'),el('div','n',name),el('div','x',text),el('i','sh')));var cb=null;if(big!=null){cb=el('b',null,'0');add(b,add(el('div','c'),cb,el('span',null,bigLabel)))}
  S.appendChild(b);requestAnimationFrame(function(){b.classList.add('in')});sfx('whoosh');if(onIn)onIn(b,cb);
  return new Promise(function(done){setTimeout(function(){b.classList.remove('in');b.classList.add('out');setTimeout(function(){b.remove();done()},500)},ms)})}
function play(a){var n=a.name||'';
  if(a.kind==='follow'){if(!C.follows)return Promise.resolve();var tt=add(el('div','toast'),el('div','i'),add(el('div','m'),el('b',null,n),el('span',null,T('just followed').toUpperCase())));
    tt.firstChild.innerHTML=HEART;S.appendChild(tt);tt.classList.add('in');sfx('follow');burst('spark',26,{x:1600,y:110,spread:300,vy:-4,vx:10,life:1.6,colour:'#BF94FF'});
    return new Promise(function(done){setTimeout(function(){tt.classList.remove('in');tt.classList.add('out');setTimeout(function(){tt.remove();done()},450)},4000)})}
  if(a.kind==='sub'||a.kind==='resub'){var tier=a.tier||1,re=a.kind==='resub';
    var text=re?T('{0} resubscribed: {1} months!',n,a.amount):tier>1?T('{0} subscribed at Tier {1}!',n,tier):T('{0} subscribed!',n);
    return banner(re?T('RESUB'):T('NEW SUB'),n,text,re?a.amount:(tier>1?tier:null),re?T('MONTHS'):T('TIER {0}','').trim(),null,7000,function(b,cb){
      if(cb){if(re)count(cb,a.amount,1400);else cb.textContent=String(tier)}sfx('sub',tier);burst('conf',120*tier,{stagger:1.5});setTimeout(function(){burst('conf',60*tier,{stagger:1})},1800);
      if(tier>=3)glow(true,'#9146FF');setTimeout(function(){glow(false)},6500)})}
  if(a.kind==='gift'){var k=a.amount||1,bomb=k>=10;
    return banner(bomb?T('GIFT BOMB'):T('GIFT SUBS'),n,k>1?T('{0} gifted {1} subs!',n,k):T('{0} gifted a sub!',n),k,T('SUBS'),bomb?'#E30613':null,bomb?10000:7000,function(b,cb){
      count(cb,k,Math.min(3000,600+k*60));sfx('gift',k);burst('gift',Math.min(160,12+k*6),{stagger:2.5,size:1.3,colour:'#9146FF'});burst('conf',Math.min(300,60+k*10),{stagger:2});
      if(bomb){glow(true,'#E30613');var iv=setInterval(function(){burst('gift',20,{size:1.4,colour:CONF[Math.floor(Math.random()*3)]})},900);setTimeout(function(){clearInterval(iv);glow(false)},8000)}})}
  if(a.kind==='cheer'){var bits=a.amount||1,c=bitsColour(bits),ms=Math.min(11000,6000+Math.log10(bits+1)*1200);
    return banner(T('BITS'),n,T('{0} cheered {1} Bits!',n,num(bits)),bits,T('BITS'),c,ms,function(b,cb){
      count(cb,bits,Math.min(3500,800+Math.log10(bits+1)*700));sfx('cheer',bits);var many=Math.min(420,18+Math.round(Math.sqrt(bits)*3));
      burst('gem',many,{stagger:Math.min(5,1+bits/2000),size:1+Math.min(1.2,bits/8000),colour:c});if(bits>=1000){glow(true,c);setTimeout(function(){glow(false)},ms-800)}})}
  if(a.kind==='raid'){var r=el('div','raid');add(r,el('div','bd'),el('div','t',T('RAID')),add(el('div','s'),el('span',null,T('{0} is raiding with {1} viewers!',n,num(a.amount)))));
    S.appendChild(r);r.classList.add('in');sfx('raid');streaks(60);glow(true,'#9146FF');setTimeout(function(){burst('conf',260,{stagger:1.2})},700);
    return new Promise(function(done){setTimeout(function(){glow(false);r.remove();done()},9100)})}
  return Promise.resolve()}
// a viewer's sound: its card, apart from the queue, at the time it plays (the server's clock)
function soundCard(a,off){if(!C.sounds)return;var wait=Math.max(0,a.at-(Date.now()+off));setTimeout(function(){
  var s=add(el('div','snd'),add(el('div','i'),el('u'),el('u'),el('u'),el('u')),add(el('div','m'),el('b',null,String(a.sound||'').toUpperCase()),el('span',null,T('{0} played {1}',a.name,'').replace(/\\s+$/,'').toUpperCase())));
  s.style.bottom=C.sy+'px';S.appendChild(s);s.classList.add('in');setTimeout(function(){s.classList.remove('in');s.classList.add('out');setTimeout(function(){s.remove()},400)},6000)},wait)}

var Q=[],busy=false,since=null,seen={};
function next(){if(busy||!Q.length)return;busy=true;var a=Q.shift();play(a).then(function(){busy=false;setTimeout(next,400)},function(){busy=false;next()})}
function take(a,off){if(seen[a.seq])return;seen[a.seq]=1;if(a.kind==='sound')soundCard(a,off);else{Q.push(a);next()}}
function poll(){fetch('/api/broadcast/twitch'+(since!=null?'?since='+since:''),{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
  var off=(j.now||Date.now())-Date.now();if(since==null){since=j.seq||0;return}(j.alerts||[]).forEach(function(a){if(a.seq>since)since=a.seq;take(a,off)})}).catch(function(){})}
if(C.demo){var D=[{kind:'follow',name:'RallyFan_99'},{kind:'sub',name:'Gravel Gremlin',tier:1},{kind:'resub',name:'FlatOutFinn',tier:1,amount:13},{kind:'gift',name:'Santa Sainz',amount:10,tier:1},
    {kind:'cheer',name:'Pacenote Pete',amount:1000},{kind:'raid',name:'OtherStreamer',amount:42},{kind:'sound',name:'Test Viewer',sound:'airhorn',at:0}],di=0;
  var demo=function(){var a=Object.assign({seq:'d'+di},D[di%D.length]);di++;take(a,0)};demo();setInterval(demo,20000)}
else{poll();setInterval(poll,4000)}
// (a browser may hold sound back until the page is clicked; OBS and Streamlabs don't)
addEventListener('click',function(){ac()});
})();
</script></body></html>`;
}
