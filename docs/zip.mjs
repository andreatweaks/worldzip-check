const END = 0x06054b50, CENTRAL = 0x02014b50;
const view = b => new DataView(b);
const fail = msg => { throw new Error(msg); };
const trim = s => s.replace(/\/$/, "");
const utf8 = new TextDecoder();

export async function inspect(file) {
  const start = Math.max(0, file.size - 65557);
  const end = view(await file.slice(start).arrayBuffer());
  let i = end.byteLength - 22;
  while (i >= 0 && !(end.getUint32(i, true) === END &&
    i + 22 + end.getUint16(i + 20, true) === end.byteLength)) i--;
  if (i < 0) fail("No readable ZIP directory. This file may not be a ZIP, or the copy may be incomplete.");
  const disk = end.getUint16(i+4,true), dirDisk = end.getUint16(i+6,true);
  const diskCount = end.getUint16(i+8,true), count = end.getUint16(i+10,true);
  const length = end.getUint32(i+12,true), offset = end.getUint32(i+16,true);
  if (disk || dirDisk || diskCount !== count) fail("Split archives aren’t supported. Check a single ZIP instead.");
  if (count === 65535 || length === 4294967295 || offset === 4294967295)
    fail("This is a ZIP64 archive. Use the Python version to check it.");
  if (length > 32 * 1024 ** 2) fail("This archive directory is too large for the browser version. Try the Python version.");
  if (offset + length > start + i) fail("The ZIP directory is incomplete.");
  const dir = view(await file.slice(offset, offset + length).arrayBuffer());
  const files = new Map(), seen = new Set(), warnings = new Set();
  for (let n=0,p=0;n<count;n++) {
    if (p+46>dir.byteLength || dir.getUint32(p,true)!==CENTRAL) fail("The ZIP directory has a broken entry.");
    const size=dir.getUint32(p+24,true), names=dir.getUint16(p+28,true),
      extras=dir.getUint16(p+30,true), comments=dir.getUint16(p+32,true);
    const q=p+46+names+extras+comments;
    if (!names || q>dir.byteLength) fail("The ZIP directory has a truncated entry.");
    const name=utf8.decode(new Uint8Array(dir.buffer,p+46,names));
    const mode=dir.getUint32(p+38,true)>>>16;
    p=q;
    const key=trim(name);
    if ((name.includes("\\") || name.includes("\0")) || /^[a-z]:/i.test(name) ||
      key.split("/").some(s=>!s || s==="." || s==="..")) {
      warnings.add("Some archive paths are unsafe or malformed and were skipped.");
      continue;
    }
    if (seen.has(key)) warnings.add("Some archive paths are duplicated.");
    seen.add(key);
    if ((mode & 0xf000)===0xa000) { warnings.add("Symbolic links were skipped."); continue; }
    if (!name.endsWith("/")) files.set(key,size);
  }
  const markers=new Set(), worlds=new Map(), regions=new Map();
  let override=false;
  for(const [name,size] of files) {
    const parts=name.split("/"), base=parts.at(-1), root=parts.slice(0,-1).join("/")||".";
    markers.add(base);
    if(parts.includes("overrides"))override=true;
    if(base==="level.dat" || base==="level.dat_old"){
      const w=worlds.get(root)||{path:root,level:"missing"};
      if(base==="level.dat")w.level=size?"present":"empty";
      worlds.set(root,w);
    }
    if(parts.at(-2)==="region" && /^r\.-?\d+\.-?\d+\.mca$/.test(base)){
      const k=parts.slice(0,-2).join("/")||".";
      regions.set(k,(regions.get(k)||0)+1);
    }
  }
  const formats=[];
  if(markers.has("modrinth.index.json"))formats.push("Modrinth pack");
  if(markers.has("manifest.json") && override)formats.push("Possible CurseForge pack");
  if(markers.has("instance.cfg") && markers.has("mmc-pack.json"))formats.push("Possible Prism/MultiMC instance");
  return {formats,worlds:Array.from(worlds.values(),w=>({...w,regions:regions.get(w.path)||0})),warnings:[...warnings]};
}

// Small, synthetic stored-entry ZIPs for an offline demo, not playable saves.
const encoder=new TextEncoder();
function crc32(bytes){
  let crc=0xffffffff;
  for(const b of bytes){crc^=b;for(let n=0;n<8;n++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^0xffffffff)>>>0;
}
export function demo(included){
  const list=included?[
    ["instance.cfg","[General]"],["mmc-pack.json","{}"],
    [".minecraft/saves/Cabin/level.dat","synthetic marker"],
    [".minecraft/saves/Cabin/region/r.0.0.mca","synthetic region"]
  ]:[["manifest.json","{}"],["overrides/options.txt","fov:0"]];
  const local=[],central=[];let offset=0,dirLength=0;
  for(const [name,value] of list){
    const a=encoder.encode(name), b=encoder.encode(value), crc=crc32(b);
    const l=new DataView(new ArrayBuffer(30)), c=new DataView(new ArrayBuffer(46));
    l.setUint32(0,0x04034b50,true);l.setUint16(4,20,true);l.setUint32(14,crc,true);
    l.setUint32(18,b.length,true);l.setUint32(22,b.length,true);l.setUint16(26,a.length,true);
    c.setUint32(0,CENTRAL,true);c.setUint16(4,20,true);c.setUint16(6,20,true);
    c.setUint32(16,crc,true);c.setUint32(20,b.length,true);c.setUint32(24,b.length,true);
    c.setUint16(28,a.length,true);c.setUint32(42,offset,true);
    offset+=30+a.length+b.length;dirLength+=46+a.length;
    local.push(l.buffer,a,b);central.push(c.buffer,a);
  }
  const end=new DataView(new ArrayBuffer(22));
  end.setUint32(0,END,true);end.setUint16(8,list.length,true);end.setUint16(10,list.length,true);
  end.setUint32(12,dirLength,true);end.setUint32(16,offset,true);
  return new Blob([...local,...central,end.buffer],{type:"application/zip"});
}
