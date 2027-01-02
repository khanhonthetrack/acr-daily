// Stars and the results filter (issue #115, mostlyevilkiwi and eremo33 on Discord, 11 Dec 2026: "with hundreds of
// finishers it's hard to find friends or teammates"): a driver stars others (one-sided, no approval: kept in this
// browser's localStorage, nothing on the server), and a result table shows All / My team / Starred. The positions stay
// the overall ones: rows are only hidden. My team: the signed-in driver's team tag (/api/me team), matched against each
// row's tag (teams' tags are unique, schema.sql teams.tag_key).
// Put into the home page's script (site.js: the daily timing sheets) and every shell() page's (leaguepages.js: an
// event's standings; timetrialpage.js: the time trial's boards; the Driver page's star by the name).
import { tq } from './i18n.js';

export const STARS_CSS = `
.starb{background:none;border:0;padding:0 4px 0 0;margin:0;cursor:pointer;color:var(--fg3);font:16px/1 sans-serif;vertical-align:-1px}
.starb:hover{color:var(--fg)}
.starb.on{color:#FFD60A}
.whobar{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.whobar button{background:none;border:1px solid var(--line2);color:var(--fg2);font:600 14px/1 'Barlow Condensed',sans-serif;
  letter-spacing:.04em;padding:7px 10px;border-radius:3px;cursor:pointer;text-transform:uppercase}
.whobar button[aria-pressed="true"]{color:var(--fg);border-color:var(--acc);background:rgba(227,6,19,.12)}
@media (pointer:coarse){.whobar button{min-height:40px}}`;

export const STARS_JS = () => `
  var STARKEY='acrStars',WHOKEY='acrWho',WHOME=null;
  function stars(){try{var a=JSON.parse(localStorage.getItem(STARKEY)||'[]');return Array.isArray(a)?a:[]}catch(e){return []}}
  function starred(sid){return stars().indexOf(String(sid))>=0}
  function setStar(sid,on){var a=stars().filter(function(x){return x!==String(sid)});if(on)a.push(String(sid));
    try{localStorage.setItem(STARKEY,JSON.stringify(a.slice(-500)))}catch(e){}}
  // a star button for a driver; onchange(): after it is changed (a table filtered on stars drawn again)
  function starBtn(sid,onchange){var b=document.createElement('button');b.type='button';
    function draw(){var on=starred(sid);b.className='starb'+(on?' on':'');b.textContent=on?'\\u2605':'\\u2606';
      b.title=on?${tq('Starred. Click to remove.')}:${tq('Star this driver (visible only to you)')};b.setAttribute('aria-pressed',on?'true':'false')}
    b.onclick=function(ev){ev.preventDefault();ev.stopPropagation();setStar(sid,!starred(sid));draw();if(onchange)onchange()};draw();return b}
  function whoMe(){if(!WHOME&&typeof MEP!=='undefined')WHOME=MEP;return WHOME||(WHOME=fetch('/api/me',{credentials:'same-origin',cache:'no-store'})
    .then(function(r){return r.ok?r.json():null}).catch(function(){return null}))}
  function whoMode(){try{var m=localStorage.getItem(WHOKEY);return m==='team'||m==='starred'?m:'all'}catch(e){return 'all'}}
  // a row's team tag (an entry's look.tag or an event row's team)
  function rowTag(x){var t=x&&(x.team||(x.look&&x.look.tag));var s=t&&(t.tag||t.text);return s?String(s).toUpperCase():''}
  // the bar over a table (made once, before \`before\`): All / My team (signed in, in a team) / Starred; redraw() on a change
  // (found again a few elements back: the swipe hint goes in front of a wide table too, so a bar looked for only right
  // before it was made again on every click: rows of ALL / MY TEAM / STARRED on a phone, e/952, 23 Dec 2026)
  function whoBar(before,redraw){var bar=before.previousElementSibling;
    for(var i=0;bar&&i<3&&bar.className!=='whobar';i++)bar=bar.previousElementSibling;
    if(!bar||bar.className!=='whobar'){bar=document.createElement('div');bar.className='whobar';before.parentNode.insertBefore(bar,before)}
    bar._redraw=redraw;
    whoMe().then(function(me){var team=me&&me.team&&me.team.tag;bar.innerHTML='';
      [['all',${tq('All')}],team?['team',${tq('My team')}]:null,['starred',${tq('Starred')}]].forEach(function(o){if(!o)return;
        var b=document.createElement('button');b.type='button';b.textContent=o[1];b.setAttribute('aria-pressed',whoMode()===o[0]?'true':'false');
        b.onclick=function(){try{localStorage.setItem(WHOKEY,o[0])}catch(e){}bar._redraw()};bar.appendChild(b)})});
    return bar}
  // the rows (each with _who = {sid, tag}) not in the filter hidden, kept out of the pages; -> how many show.
  // A table's header row and rows marked data-nopage before are left as they are.
  function whoApply(rows,done){whoMe().then(function(me){var m=whoMode(),mine=me&&me.team&&String(me.team.tag).toUpperCase(),n=0;
    if(m==='team'&&!mine)m='all';
    rows.forEach(function(r){var w=r._who;if(!w)return;
      var keep=m==='all'||(m==='starred'?starred(w.sid):w.tag&&w.tag===mine)||(me&&me.steamId===w.sid);
      if(keep){r.removeAttribute('data-nopage');r.style.display='';n++}else{r.setAttribute('data-nopage','');r.style.display='none'}});
    done(m,n)})}
`;
