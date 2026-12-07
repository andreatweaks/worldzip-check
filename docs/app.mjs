import {inspect,demo} from "./zip.mjs";
const $=id=>document.getElementById(id), output=$("result"), drop=$("drop");
let run=0;
function line(tag,text){
  const node=document.createElement(tag);
  node.textContent=text;output.append(node);return node;
}
async function show(file,label){
  const id=++run;
  output.className="";output.replaceChildren();line("p","Reading ZIP directory…");
  try{
    const res=await inspect(file);
    if(id!==run)return;
    output.replaceChildren();line("p",label);
    const found=res.worlds.filter(w=>w.level==="present").length;
    line("h2",found? `${found} world ${found===1?"folder":"folders"} found`:"No complete world markers found");
    output.className=found&&!res.warnings.length&&res.worlds.every(w=>w.level==="present")?"":"warning";
    if(res.formats.length)line("p",res.formats.join(" · "));
    if(res.worlds.length){
      const ul=line("ul","");
      for(const w of res.worlds){
        const item=document.createElement("li");
        item.textContent=`${w.path} · level.dat ${w.level} · ${w.regions} direct region files`;
        ul.append(item);
      }
    }
    if(!found)line("p","A modpack export can contain mods and settings but no player saves. Keep the original and check a world backup before moving.");
    for(const warning of res.warnings)line("p",warning);
    line("p","Directory check only. This does not verify playability.");
  }catch(error){
    if(id!==run)return;
    output.className="warning";output.replaceChildren();line("h2","Couldn’t check this file");line("p",error.message);
  }
}
$("zip").addEventListener("change",e=>{const f=e.target.files[0]; if(f)show(f,f.name);e.target.value="";});
for(const type of ["dragover","drop"])document.addEventListener(type,e=>{
  if(e.dataTransfer?.types.includes("Files"))e.preventDefault();
});
drop.addEventListener("dragover",e=>{e.preventDefault();drop.classList.add("over");});
drop.addEventListener("dragleave",e=>{if(!drop.contains(e.relatedTarget))drop.classList.remove("over");});
drop.addEventListener("drop",e=>{e.preventDefault();drop.classList.remove("over");const f=e.dataTransfer.files[0];if(f)show(f,f.name);});
$("missing").addEventListener("click",()=>show(demo(false),"Demo ZIP · modpack export"));
$("included").addEventListener("click",()=>show(demo(true),"Demo ZIP · instance backup"));
