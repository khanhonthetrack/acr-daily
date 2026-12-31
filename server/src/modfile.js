// What the mods form (/mods, src/modspage.js) reads of a mod's file, in the sender's own browser: nothing of it is
// uploaded. Its size and SHA-256 (what the app checks the others' downloads against), and what is inside: that it is a
// mod for the game at all, whether it is a stage or a car, its stages' ids, and whether the game would list them (src/modcheck.js).
//
// The SHA-256 is made here piece by piece: the browser's own (crypto.subtle) takes the whole file in memory, and a stage
// is often 1 to 4 GB. Of a .zip only its list and its small index files (.utoc) are read; a .7z or .rar can't be looked
// into here, so its stages are typed in. A .tcacr is a zip too: its stage's id is made from its stage.json, as the app
// makes it (client tcstage.stage_id: keep the two the same).
//
// Plain functions as a string for the page's script (test/mods.test.mjs runs them): no backticks and no ${ in it.

// (client stagelist.package_id of DT_TracksVariants, DT_Tracks of Laukaa's own, and of DT_Cars: their data in an index)
export const LIST_IDS = ['98a3c36f5f19023e00000001', '4539726b06fc64e600000001'], CARS_ID = '299ea20659695f3600000001';
// (client tcstage.TAKEN and CATALOGUE: the letters other sets have, and whose digests they are)
export const TC_TAKEN = ['Ln', 'Pt', 'Th', 'Uz'];
export const TC_OWN = { c1ec94ad: 'Vt', a7835a88: 'Vp', '7e508d3a': 'Yf', d53532de: 'Lf', '31acf99c': 'Sx', ef05c233: 'Zr', f4b9dfaa: 'Rx' };

export const MODFILE_JS = String.raw`
  var SHA_K=[];(function(){for(var n=2,i=0;i<64;n++){for(var p=true,f=2;f*f<=n;f++)if(n%f===0){p=false;break}
    if(p){SHA_K[i++]=((Math.pow(n,1/3)%1)*4294967296)|0}}})();
  // SHA-256 a piece at a time: {update(bytes), hex()}
  function sha256(){var H=new Int32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
    var W=new Int32Array(64),K=new Int32Array(SHA_K),rest=new Uint8Array(64),n=0,total=0;
    function block(b,o){var i,x,y,a=H[0],c=H[1],d=H[2],e=H[3],f=H[4],g=H[5],h=H[6],k=H[7];
      for(i=0;i<16;i++,o+=4)W[i]=(b[o]<<24)|(b[o+1]<<16)|(b[o+2]<<8)|b[o+3];
      for(;i<64;i++){x=W[i-15];y=W[i-2];
        W[i]=(W[i-16]+W[i-7]+((x>>>7|x<<25)^(x>>>18|x<<14)^(x>>>3))+((y>>>17|y<<15)^(y>>>19|y<<13)^(y>>>10)))|0}
      for(i=0;i<64;i++){x=(k+((f>>>6|f<<26)^(f>>>11|f<<21)^(f>>>25|f<<7))+((f&g)^(~f&h))+K[i]+W[i])|0;
        y=(((a>>>2|a<<30)^(a>>>13|a<<19)^(a>>>22|a<<10))+((a&c)^(a&d)^(c&d)))|0;
        k=h;h=g;g=f;f=(e+x)|0;e=d;d=c;c=a;a=(x+y)|0}
      H[0]+=a;H[1]+=c;H[2]+=d;H[3]+=e;H[4]+=f;H[5]+=g;H[6]+=h;H[7]+=k}
    return {update:function(b){var o=0;total+=b.length;
        if(n){while(n<64&&o<b.length)rest[n++]=b[o++];if(n<64)return;block(rest,0);n=0}
        for(;o+64<=b.length;o+=64)block(b,o);
        while(o<b.length)rest[n++]=b[o++]},
      hex:function(){var t=new Uint8Array(n<56?64:128),bits=total*8,i;t.set(rest.subarray(0,n));t[n]=128;
        for(i=0;i<8;i++)t[t.length-1-i]=Math.floor(bits/Math.pow(256,i))%256;
        block(t,0);if(t.length>64)block(t,64);
        return [].map.call(H,function(x){return ('0000000'+(x>>>0).toString(16)).slice(-8)}).join('')}}}

  function bytesAt(file,from,to){return file.slice(from,to).arrayBuffer().then(function(a){return new Uint8Array(a)})}
  // the whole file's SHA-256, 4 MB at a time (the page stays alive); on(0..1); gone(): another file was picked
  function fileSha(file,on,gone){var h=sha256(),at=0,step=4194304;
    function next(){if(gone&&gone())return Promise.reject(new Error('gone'));if(at>=file.size)return h.hex();
      return bytesAt(file,at,Math.min(file.size,at+step)).then(function(b){h.update(b);at+=b.length;if(on)on(at/file.size);
        return new Promise(function(ok){setTimeout(ok,0)}).then(next)})}
    return Promise.resolve().then(next)}

  function num(b,o,n){var v=0;for(var i=n-1;i>=0;i--)v=v*256+b[o+i];return v}
  // a zip's list: [{name, method, packed, size, at}], or null (not a zip); one over 4 GB too (zip64)
  function zipList(file){var tail=Math.min(file.size,65557);
    return bytesAt(file,file.size-tail,file.size).then(function(b){var i=b.length-22;
      while(i>=0&&num(b,i,4)!==0x06054b50)i--;if(i<0)return null;
      var size=num(b,i+12,4),at=num(b,i+16,4),big=i>=20&&num(b,i-20,4)===0x07064b50?num(b,i-12,8):-1;
      var where=big<0?Promise.resolve([at,size]):bytesAt(file,big,big+56).then(function(e){return num(e,0,4)===0x06064b50?[num(e,48,8),num(e,40,8)]:[at,size]});
      return where.then(function(w){if(w[1]>67108864||w[0]+w[1]>file.size)return null;
        return bytesAt(file,w[0],w[0]+w[1]).then(function(d){var out=[],o=0,td=new TextDecoder();
          while(o+46<=d.length&&num(d,o,4)===0x02014b50){var nl=num(d,o+28,2),xl=num(d,o+30,2),cl=num(d,o+32,2);
            var e={name:td.decode(d.subarray(o+46,o+46+nl)).replace(/\\/g,'/'),method:num(d,o+10,2),packed:num(d,o+20,4),size:num(d,o+24,4),at:num(d,o+42,4)};
            for(var x=o+46+nl,end=x+xl;x+4<=end;x+=4+num(d,x+2,2))if(num(d,x,2)===1){var p=x+4;
              if(e.size===4294967295){e.size=num(d,p,8);p+=8}if(e.packed===4294967295){e.packed=num(d,p,8);p+=8}if(e.at===4294967295)e.at=num(d,p,8)}
            out.push(e);o+=46+nl+xl+cl}
          return out})})})}
  function zipRead(file,e){return bytesAt(file,e.at,e.at+30).then(function(h){
    if(num(h,0,4)!==0x04034b50)throw new Error('zip');var from=e.at+30+num(h,26,2)+num(h,28,2),part=file.slice(from,from+e.packed);
    if(e.method===0)return part.arrayBuffer();if(e.method!==8||typeof DecompressionStream==='undefined')throw new Error('zip');
    return new Response(part.stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer()}).then(function(a){return new Uint8Array(a)})}

  // the sheet a maker filled in (mod.json, src/modtemplate.js) and the picture beside it (cover.jpg, .png, .webp): {sheet: {what is filled in} or null,
  // cover: a Blob or null}. Whatever is wrong with them: as if they weren't there, the form asks for the rest
  function sheetIn(file){var no={sheet:null,cover:null};if(!/\.zip$/i.test(file.name))return Promise.resolve(no);
    return zipList(file).then(function(l){if(!l)return no;
      function named(re,max){return l.filter(function(e){var p=e.name.split('/');return p.length<=3&&re.test(p[p.length-1])&&e.size>0&&e.size<=max}).sort(function(a,b){return a.name.split('/').length-b.name.split('/').length})[0]}
      var j=named(/^mod\.json$/i,65536),c=named(/^cover\.(jpe?g|png|webp)$/i,20971520),out={sheet:null,cover:null};
      return (j?zipRead(file,j).then(function(b){out.sheet=sheetOf(JSON.parse(new TextDecoder().decode(b).replace(/^\ufeff/,'')))}).catch(function(){}):Promise.resolve())
        .then(function(){return c?zipRead(file,c).then(function(b){out.cover=new Blob([b],{type:/png$/i.test(c.name)?'image/png':/webp$/i.test(c.name)?'image/webp':'image/jpeg'})}).catch(function(){}):null}).then(function(){return out})}).catch(function(){return no})}
  // (only what is a text of a sensible length, and nothing the template itself says in <...>)
  function sheetOf(j){if(!j||typeof j!=='object')return null;function s(v,n){v=typeof v==='string'||typeof v==='number'?String(v).trim():'';return v&&v.length<=n&&!/^<.*>$/.test(v)?v:''}
    var out={kind:j.kind==='car'||j.kind==='stage'?j.kind==='car'?'car':'track':'',title:s(j.name,60),version:s(j.version,40),author:s(j.made_by,60),location:s(j.country_or_region,30),
      surface:['Tarmac','Gravel','Snow','Mixed'].filter(function(x){return x.toLowerCase()===s(j.surface,20).toLowerCase()})[0]||'',description:s(j.description,2000),link:/^https:\/\//.test(s(j.page,500))?s(j.page,500):'',build:/^\d{6,12}$/.test(s(j.game_build,12))?s(j.game_build,12):'',
      stages:(Array.isArray(j.stages)?j.stages:[]).slice(0,24).map(function(x){return {stageId:s(x&&x.id,60),name:s(x&&x.name,60)}}).filter(function(x){return x.name})};
    return out}

  function holds(b,hex){var w=hex.match(/../g).map(function(x){return parseInt(x,16)}),i=-1;
    while((i=b.indexOf(w[0],i+1))>=0){for(var k=1;k<w.length&&b[i+k]===w[k];k++);if(k===w.length)return true}return false}
  // the id the app gives a .tcacr's stage, from its stage.json's SHA-256 (client tcstage.stage_id)
  function tcId(digest){var n=parseInt(digest.slice(0,12),16),d8=digest.slice(0,8);
    for(;;n++){var code=String.fromCharCode(65+n%26)+String.fromCharCode(97+Math.floor(n/26)%26);
      var own=Object.keys(TC_OWN).filter(function(d){return TC_OWN[d]===code})[0];
      if(TC_TAKEN.indexOf(code)<0&&(!own||own===d8))return 'AcrXs'+code+('0'+Math.floor(n/676)%100).slice(-2)+'x'+d8}}

  // what is inside: {read (false: a .7z or .rar, not looked into), game (it holds the game's files), stages: [ids],
  // kind: 'track' | 'car' | null, twice (the same file in it more than once: versions to choose from), packed (in a way few programs
  // open: Windows' own over 2 GB, Deflate64), entry: 'list' | 'app' | 'none' | null (src/modcheck.js)}
  function lookInside(file){var none={read:false,game:true,stages:[],kind:null,twice:false,packed:false,entry:null};
    if(/\.(7z|rar)$/i.test(file.name))return Promise.resolve(none);
    return zipList(file).then(function(list){if(!list)return {read:true,game:false,stages:[],kind:null,twice:false,packed:false,entry:null};
      var out={read:true,game:false,stages:[],kind:null,twice:false,packed:false,entry:null},lists=0,seen={},json=list.filter(function(e){return e.name==='stage/stage.json'})[0];
      if(json)return zipRead(file,json).then(function(b){var h=sha256();h.update(b);var j={};try{j=JSON.parse(new TextDecoder().decode(b))}catch(e){}
        return {read:true,game:j.schema==='acrxs/stage-ir',stages:[{stageId:tcId(h.hex())+'FullForward',name:String(j.name||'')}],kind:'track',twice:false,packed:false,entry:'list'}});
      list.forEach(function(e){var n=e.name.split('/').pop().toLowerCase();if(!/\.(pak|ucas|utoc|tcacr)$/.test(n))return;
        out.game=true;if(e.method!==0&&e.method!==8)out.packed=true;if(/\.tcacr$/.test(n))out.kind='track';if(seen[n])out.twice=true;seen[n]=1});
      if(out.packed)return out;
      var todo=list.filter(function(e){return /\.utoc$/i.test(e.name)&&e.size<134217728});
      return todo.reduce(function(p,e){return p.then(function(){return zipRead(file,e)}).then(function(b){
        var re=/DT_Pacenote([A-Za-z0-9_]{3,60})/g,m,s=new TextDecoder('latin1').decode(b);
        // (ACR Map Generator names a variant's notes by its end alone, DT_Pacenote_half1_reverse, in the folder of its level: the level's
        // name goes before it. Goesselsberg's six had to be typed in by its maker, 30 Dec 2026)
        var ids=[],um=/([A-Za-z0-9_]{3,60})\.umap/g,levels=[];while((m=re.exec(s)))if(ids.indexOf(m[1])<0)ids.push(m[1]);
        while(ids.some(function(i){return i[0]==='_'})&&(m=um.exec(s)))if(!/^[0-9A-Z]{25}$/.test(m[1])&&levels.indexOf(m[1])<0)levels.push(m[1]);
        var level=levels.filter(function(l){return ids.some(function(i){return i.indexOf(l)===0})}).sort(function(a,b){return b.length-a.length})[0]||(levels.length===1?levels[0]:'');
        ids.forEach(function(i){if(i[0]==='_')i=level+i;if(!out.stages.some(function(x){return x.stageId===i}))out.stages.push({stageId:i,name:''})});
        if(LIST_IDS.some(function(h){return holds(b,h)}))lists++;
        if(lists||out.stages.length)out.kind='track';else if(!out.kind&&holds(b,CARS_ID))out.kind='car'},function(){})},
        Promise.resolve()).then(function(){
        // (pace notes named without the direction: what the mod's own stage list calls the stage, FullForward as a rule. Its rows' names are plain
        // in a small container; none there: as the notes have it, some stages end otherwise, ...Full, ...Nord)
        // (worldlaps' list has WLU_4PuertasForward, its pace notes WL_WLU_4Puertas: the end of it too. ACR Builder's are FullForward, list or no list)
        var builder=out.stages.length&&out.stages.every(function(x){return /^Acrb[A-Z0-9]/.test(x.stageId)});if(out.stages.length)out.entry=lists?'list':builder?'app':'none';
        // (Olympus Rally Reverse: the end of its name, no direction)
        var open=function(id){return !(/^Acrb[A-Z0-9]/.test(id)?/Full(Forward|Reverse)$/:/(forward|reverse)$/i).test(id)};
        // (its notes say ...SS1Forward, its list ...SS1FullForward: the list's, when it hasn't the other)
        var full=function(id){var f=id.replace(/(Full)?(Forward|Reverse)$/,'Full$2');return lists&&f!==id?f:''};
        var bare=out.stages.filter(function(x){return open(x.stageId)||full(x.stageId)}),small=list.filter(function(e){return /\.ucas$/i.test(e.name)&&e.size<16777216});
        if(!bare.length)return out;
        return small.reduce(function(p,e){return p.then(function(){return zipRead(file,e)}).then(function(b){var s=new TextDecoder('latin1').decode(b);
          bare.forEach(function(x){var f=full(x.stageId);if(f&&s.indexOf(f)>=0&&s.indexOf(x.stageId)<0){x.stageId=f;return}if(!open(x.stageId))return;
            var d=['FullForward','FullReverse','Forward','Reverse'].filter(function(w){return s.indexOf(x.stageId+w)>=0})[0];if(d){x.stageId+=d;return}
            for(var c=x.stageId.indexOf('_');c>=0;c=x.stageId.indexOf('_',c+1)){var end=x.stageId.slice(c+1);if(end.length<6)return;
              d=['FullForward','FullReverse','Forward','Reverse'].filter(function(w){return s.indexOf(end+w)>=0})[0];if(d){x.stageId=end+d;return}}})},function(){})},Promise.resolve()).then(function(){
          bare.forEach(function(x){if(/^Acrb[A-Z0-9]/.test(x.stageId)&&open(x.stageId))x.stageId+='FullForward'});return out})})},function(){return none})}
`;
/** MODFILE_JS with what it needs before it, for a page's script. */
export const modFileJs = () => `var LIST_IDS=${JSON.stringify(LIST_IDS)},CARS_ID='${CARS_ID}',TC_TAKEN=${JSON.stringify(TC_TAKEN)},TC_OWN=${JSON.stringify(TC_OWN)};${MODFILE_JS}`;
